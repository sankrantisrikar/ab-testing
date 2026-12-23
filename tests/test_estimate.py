"""Every estimator against an independent implementation: SciPy or statsmodels."""
import numpy as np
import pytest
import statsmodels.api as sm
from scipy import stats

from abtest.estimate import Sums, covariate_difference, cuped, cuped_slope, difference, ratio, ratio_ignoring_users
from abtest.interval import fixed_p_value, fixed_width
from abtest.simulate import arms, before_and_after, sessions_and_clicks


@pytest.fixture
def rng():
    return np.random.default_rng(7)


def split(y, x, treated):
    return Sums.of(y, x, ~treated).at(0), Sums.of(y, x, treated).at(0)


@pytest.mark.parametrize("sizes", [(50, 400), (300, 300), (3, 5)])
def test_welch_matches_scipy(rng, sizes):
    a, b = rng.lognormal(size=sizes[0]), rng.lognormal(0.2, 1.3, size=sizes[1])
    ours, theirs = difference(Sums.of(a).at(0), Sums.of(b).at(0)), stats.ttest_ind(b, a, equal_var=False)
    interval = theirs.confidence_interval(0.95)
    assert ours.df == pytest.approx(theirs.df)
    assert fixed_p_value(ours) == pytest.approx(theirs.pvalue)
    assert ours.effect - fixed_width(ours) == pytest.approx(interval.low)
    assert ours.effect + fixed_width(ours) == pytest.approx(interval.high)


def test_cuped_effect_matches_regression_with_a_covariate(rng):
    treated = arms(rng, (3000,), 0.3)
    x, y = before_and_after(rng, (3000,), 0.6)
    y = 5 + y + 0.2 * treated
    ours = cuped(*split(y, x, treated))
    model = sm.OLS(y, sm.add_constant(np.column_stack([treated, x]))).fit()
    assert ours.effect == pytest.approx(model.params[1])
    assert cuped_slope(*split(y, x, treated)) == pytest.approx(model.params[2])
    assert ours.se == pytest.approx(model.get_robustcov_results("HC1").bse[1], rel=0.01)


def test_ratio_matches_regression_clustered_by_user(rng):
    """One row per session, errors clustered by user, no small-sample correction."""
    users = 800
    treated = arms(rng, (users,), 0.4)
    sessions, clicks = sessions_and_clicks(rng, (users,))
    rows = np.repeat(np.arange(users), sessions)
    order = np.arange(len(rows)) - np.repeat(np.cumsum(sessions) - sessions, sessions)
    clicked = (order < clicks[rows]).astype(float)
    model = sm.OLS(clicked, sm.add_constant(treated[rows].astype(float))).fit(
        cov_type="cluster", cov_kwds={"groups": rows, "use_correction": False})
    sums = split(clicks, sessions, treated)
    ours = ratio(*sums)
    assert ours.effect == pytest.approx(model.params[1])
    assert ours.se == pytest.approx(model.bse[1], rel=0.005)
    independent = sm.OLS(clicked, sm.add_constant(treated[rows].astype(float))).fit().bse[1]
    assert ratio_ignoring_users(*sums).se == pytest.approx(independent, rel=0.01)
    assert ours.se > 1.2 * independent


def test_ratio_with_one_row_per_user_is_the_plain_difference(rng):
    y, treated = rng.normal(3, 1, 500), arms(rng, (500,), 0.5)
    sums = split(y, np.ones(500), treated)
    assert ratio(*sums).effect == pytest.approx(difference(*sums).effect)
    assert ratio(*sums).se == pytest.approx(difference(*sums).se)


def test_running_totals_equal_starting_again_each_day(rng):
    treated, starts = arms(rng, (900,), 0.5), np.array([0, 100, 350, 600])
    x, y = before_and_after(rng, (900,), 0.5)
    running = cuped(Sums.of(y, x, ~treated, starts), Sums.of(y, x, treated, starts))
    for day, end in enumerate([100, 350, 600, 900]):
        fresh = cuped(*split(y[:end], x[:end], treated[:end]))
        assert running.effect[day] == pytest.approx(fresh.effect)
        assert running.se[day] == pytest.approx(fresh.se)


def test_many_experiments_at_once_equal_one_at_a_time(rng):
    treated = arms(rng, (5, 200), 0.5)
    y = rng.normal(size=(5, 200))
    together = difference(*split(y, None, treated))
    alone = [difference(*split(y[i], None, treated[i])).effect for i in range(5)]
    assert together.effect == pytest.approx(np.array(alone))


def test_parts_can_be_added(rng):
    y, x = rng.normal(size=100), rng.normal(size=100)
    whole, parts = Sums.of(y, x).at(0), Sums.of(y[:40], x[:40]).at(0) + Sums.of(y[40:], x[40:]).at(0)
    assert whole.xy == pytest.approx(parts.xy) and whole.n == parts.n


def test_swapping_the_arms_flips_the_sign(rng):
    treated = arms(rng, (400,), 0.5)
    x, y = before_and_after(rng, (400,), 0.5)
    a, b = split(y, x + 5, treated)
    for estimator in (difference, cuped, ratio, covariate_difference):
        assert estimator(a, b).effect == pytest.approx(-estimator(b, a).effect)
        assert estimator(a, b).se == pytest.approx(estimator(b, a).se)


def test_too_little_data_never_gives_an_answer():
    empty, one, flat = Sums.of([1.0], member=[0]).at(0), Sums.of([5.0]).at(0), Sums.of([1.0, 1.0]).at(0)
    for a, b in [(empty, one), (one, one), (one, flat), (flat, flat)]:
        assert np.isinf(difference(a, b).se) and np.isinf(fixed_width(difference(a, b)))
        assert fixed_p_value(difference(a, b)) == 1


def test_a_useless_covariate_changes_nothing(rng):
    y, treated = rng.normal(size=300), arms(rng, (300,), 0.5)
    sums = split(y, np.full(300, 4.0), treated)
    assert cuped(*sums).effect == pytest.approx(difference(*sums).effect)


def test_large_offsets_do_not_destroy_precision(rng):
    """Sums of squares lose digits when the mean is far larger than the spread."""
    y, treated = rng.normal(size=1000), arms(rng, (1000,), 0.5)
    assert difference(*split(y + 1e4, None, treated)).se == pytest.approx(difference(*split(y, None, treated)).se, 1e-5)
