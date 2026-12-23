"""The always-valid boundary, checked against its formula, its purpose and small seeded simulations."""
import numpy as np
import pytest
from scipy import integrate, stats
from scipy.optimize import minimize_scalar

from abtest.estimate import Estimate, Sums, difference
from abtest.interval import (
    always_valid_multiplier,
    always_valid_p_value,
    always_valid_width,
    fixed_width,
    tuning,
)
from abtest.simulate import METRICS, arms
from bench.peeking import exact_peeking_error


def estimate(z, n):
    z = np.asarray(z, dtype=float)
    return Estimate(z, np.ones_like(z), np.full_like(z, 1e9), np.asarray(n, dtype=float))


def test_boundary_is_where_the_mixture_evidence_reaches_one_over_alpha():
    """Average the likelihood ratio over normally distributed effects by numerical integration, not by formula."""
    planned, n, alpha = 1000, 400, 0.05
    z = float(always_valid_multiplier(n, planned, alpha))
    spread = np.sqrt(tuning(alpha) * n / planned)  # of the effect, measured in standard errors at n

    def weighted(shift):
        return np.exp(shift * z - shift**2 / 2) * stats.norm.pdf(shift, scale=spread)

    evidence, _ = integrate.quad(weighted, -40, 40, limit=500)
    assert evidence == pytest.approx(1 / alpha, rel=1e-6)


def test_always_wider_than_one_look_and_narrowest_near_the_plan():
    n = np.arange(100, 100_000, 100)
    assert (always_valid_multiplier(n, 10_000) > 2.7).all()

    def width(users):
        return always_valid_multiplier(10_000, users) / np.sqrt(10_000)

    best = minimize_scalar(width, bounds=(1_000, 100_000), method="bounded").x
    assert 0.8 < best / 10_000 < 1.25


def test_p_value_and_interval_agree_and_the_p_value_never_rises():
    rng = np.random.default_rng(3)
    n = np.arange(1, 201) * 50
    walk = rng.normal(0.25, 1, 200).cumsum() / np.sqrt(np.arange(1, 201))
    e = estimate(walk, n)
    crossed = np.maximum.accumulate(np.abs(e.effect) > always_valid_width(e, 5000))
    p = always_valid_p_value(e, 5000)
    assert crossed.any() and not crossed.all()
    assert ((p < 0.05) == crossed).all()
    assert (np.diff(p) <= 0).all() and p.max() <= 1


def test_no_users_means_no_interval():
    assert np.isinf(always_valid_multiplier(0, 1000))


def test_exact_peeking_error_matches_two_looks_from_scipy():
    limit = stats.norm.ppf(0.975)
    both = stats.multivariate_normal([0, 0], [[1, np.sqrt(0.5)], [np.sqrt(0.5), 1]])
    inside = both.cdf([limit, limit], lower_limit=[-limit, -limit])
    assert exact_peeking_error(1) == pytest.approx(0.05, abs=1e-5)
    assert exact_peeking_error(2) == pytest.approx(1 - inside, abs=1e-4)


def test_peeking_breaks_the_fixed_interval_but_not_the_always_valid_one():
    """2,000 experiments without an effect, 50 looks each. The full version is bench/peeking.py."""
    rng = np.random.default_rng(11)
    treated = arms(rng, (2000, 5000), 0.5)
    y = METRICS["minutes"].draw(rng, treated.shape, 0.0)
    starts = np.arange(0, 5000, 100)
    e = difference(Sums.of(y, None, ~treated, starts), Sums.of(y, None, treated, starts))
    fixed = np.abs(e.effect) > fixed_width(e)
    valid = np.abs(e.effect) > always_valid_width(e, 5000)
    error = 4 * np.sqrt(0.32 * 0.68 / 2000)
    assert abs(fixed.any(axis=1).mean() - exact_peeking_error(50)) < error
    assert abs(fixed[:, -1].mean() - 0.05) < 0.02
    assert 0 < valid.any(axis=1).mean() <= 0.05
