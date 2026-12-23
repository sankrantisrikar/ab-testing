"""Sample size against statsmodels, and the split check against SciPy and simulation."""
import numpy as np
import pytest
from scipy import stats
from statsmodels.stats.power import NormalIndPower

from abtest.power import power, smallest_effect, users_needed
from abtest.split import ALPHA, split_evidence, split_is_broken, split_p_value


@pytest.mark.parametrize("share", [0.5, 0.2, 0.9])
def test_sample_size_matches_statsmodels(share):
    control = NormalIndPower().solve_power(0.1, alpha=0.05, power=0.8, ratio=share / (1 - share))
    assert users_needed(0.8, 8, share) == pytest.approx(control / (1 - share), abs=1.5)


def test_power_functions_undo_each_other():
    users = users_needed(0.5, 8, 0.3, power=0.9, sd_treatment=10)
    assert power(users, 0.5, 8, 0.3, sd_treatment=10) == pytest.approx(0.9, abs=1e-3)
    assert smallest_effect(users, 8, 0.3, power=0.9, sd_treatment=10) == pytest.approx(0.5, rel=1e-3)
    assert power(1000, 0, 8) == pytest.approx(0.05)


def test_uneven_splits_and_smaller_effects_cost_users():
    assert users_needed(0.5, 8, 0.1) > 2.7 * users_needed(0.5, 8)
    assert users_needed(0.25, 8) == pytest.approx(4 * users_needed(0.5, 8), rel=0.01)


def test_impossible_plans_are_refused():
    with pytest.raises(ValueError):
        users_needed(0, 8)
    with pytest.raises(ValueError):
        users_needed(1, 8, 1.0)


def test_split_p_value_matches_scipy():
    for control, treatment, share in [(5000, 5200, 0.5), (900, 80, 0.1), (10, 10, 0.5)]:
        n = control + treatment
        theirs = stats.chisquare([control, treatment], [n * (1 - share), n * share]).pvalue
        assert split_p_value(control, treatment, share) == pytest.approx(theirs)


@pytest.mark.parametrize("share", [0.5, 0.1])
def test_split_evidence_is_a_fair_bet(share):
    """If the split is right, the evidence averages exactly 1. That is what makes it safe to watch."""
    n = 500
    treated = np.arange(n + 1)
    average = (stats.binom.pmf(treated, n, share) * split_evidence(n - treated, treated, share)).sum()
    assert average == pytest.approx(1)


def test_split_alarm_stays_on_and_catches_lost_users():
    days = np.arange(1, 29)
    assert not split_is_broken(500 * days, 500 * days).any()
    broken = split_is_broken(500 * days, 450 * days)
    assert broken[-1] and (np.diff(broken.astype(int)) >= 0).all()
    late = split_is_broken(np.array([500, 1000, 2000]), np.array([500, 700, 2000]))
    assert late.tolist() == [False, True, True]


def test_split_alarm_works_for_an_uneven_plan():
    """10% planned, 8% seen. An alternative centred on 50% would look in the wrong place and miss this."""
    days = np.arange(1, 29)
    assert not split_is_broken(900 * days, 100 * days, 0.1).any()
    assert split_is_broken(900 * days, 80 * days, 0.1)[-1]


def test_split_alarm_rarely_fires_on_a_right_split():
    rng = np.random.default_rng(5)
    treated = rng.binomial(1000, 0.5, (20_000, 28))
    alarms = split_is_broken((1000 - treated).cumsum(axis=1), treated.cumsum(axis=1))[:, -1]
    assert alarms.mean() <= ALPHA
