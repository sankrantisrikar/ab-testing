"""CUPED and ratio metrics: what they gain, and how the wrong version fails."""
import os
import time

import numpy as np
from scipy import special

from abtest.estimate import Sums, covariate_difference, cuped, difference, ratio, ratio_ignoring_users
from abtest.interval import fixed_width
from abtest.simulate import TRUE_RATIO, arms, before_and_after, sessions_and_clicks
from bench.common import SIMULATIONS, in_batches, rate, run_all, save

ALPHA = 0.05
CORRELATIONS = (0.0, 0.3, 0.5, 0.7, 0.9)
USERS = 2_000
EFFECT = 0.1  # in standard deviations of the metric
MOVED = (0.0, 0.05, 0.1, 0.2, 0.5)  # how far the treatment pushes the covariate, in standard deviations
LEAK_CORRELATION = 0.7
CHECK_ALPHA = 0.001


def split(y, x, treated):
    return Sums.of(y, x, ~treated).at(0), Sums.of(y, x, treated).at(0)


def wrong(estimate, truth, alpha=ALPHA):
    return np.abs(estimate.effect - truth) > fixed_width(estimate, alpha)


def ratio_of_variances(top, bottom, groups=50) -> list[float]:
    """Variance of one set of estimates over another, with a 95% half-width from groups of simulations."""
    parts = [a.var(ddof=1) / b.var(ddof=1) for a, b in zip(
        np.array_split(top, groups), np.array_split(bottom, groups), strict=True)]
    return [float(top.var(ddof=1) / bottom.var(ddof=1)), float(1.96 * np.std(parts, ddof=1) / np.sqrt(groups))]


def cuped_gain(case, correlation, skewed):
    """Skewed: both numbers are exp(normal), like spend. The correlation is then lower than the one put in."""
    log_covariance = correlation  # standard normals
    if skewed:
        actual = float((np.exp(log_covariance) - 1) / (np.e - 1))
        sd = float(np.sqrt((np.e - 1) * np.e))
    else:
        actual, sd = correlation, 1.0
    truth = EFFECT * sd

    def simulate(rng, count):
        treated = arms(rng, (count, USERS), 0.5)
        x, y = before_and_after(rng, treated.shape, correlation)
        if skewed:
            x, y = np.exp(x), np.exp(y)
        control, treatment = split(y + truth * treated, x, treated)
        plain, adjusted = difference(control, treatment), cuped(control, treatment)
        return {"plain": plain.effect, "cuped": adjusted.effect, "cuped_wrong": wrong(adjusted, truth),
                "plain_found": wrong(plain, 0), "cuped_found": wrong(adjusted, 0)}

    seen = in_batches(simulate, USERS, 5000 + case)
    variance, error = ratio_of_variances(seen["cuped"], seen["plain"])
    return {"correlation": actual, "skewed": skewed, "users": USERS, "effect_in_sd": EFFECT,
            "variance_removed": 1 - variance, "variance_removed_error": error, "variance_removed_theory": actual**2,
            "bias_in_sd": float(seen["cuped"].mean() / sd - EFFECT),
            "bias_error": float(1.96 * seen["cuped"].std() / sd / np.sqrt(SIMULATIONS)),
            "coverage": rate(~seen["cuped_wrong"], at_least=1 - ALPHA),
            "power_plain": rate(seen["plain_found"]), "power_cuped": rate(seen["cuped_found"])}


def covariate_moved_by_treatment(case, moved):
    def simulate(rng, count):
        treated = arms(rng, (count, USERS), 0.5)
        x, y = before_and_after(rng, treated.shape, LEAK_CORRELATION)
        control, treatment = split(y + EFFECT * treated, x + moved * treated, treated)
        adjusted, plain = cuped(control, treatment), difference(control, treatment)
        return {"effect": adjusted.effect, "wrong": wrong(adjusted, EFFECT), "plain_wrong": wrong(plain, EFFECT),
                "caught": wrong(covariate_difference(control, treatment), 0, CHECK_ALPHA)}

    seen = in_batches(simulate, USERS, 6000 + case)
    return {"covariate_moved": moved, "true_effect": EFFECT, "users": USERS, "correlation": LEAK_CORRELATION,
            "average_estimate": float(seen["effect"].mean()),
            "average_estimate_error": float(1.96 * seen["effect"].std() / np.sqrt(SIMULATIONS)),
            "bias_theory": -LEAK_CORRELATION * moved, "coverage_cuped": rate(~seen["wrong"]),
            "coverage_plain": rate(~seen["plain_wrong"], at_least=1 - ALPHA), "check_alarm": rate(seen["caught"])}


def ratio_metric(case, users, share):
    def simulate(rng, count, lift):
        treated = arms(rng, (count, users), share)
        sessions, clicks = sessions_and_clicks(rng, treated.shape, lift * treated)
        sums = split(clicks, sessions, treated)
        delta, naive = ratio(*sums), ratio_ignoring_users(*sums)
        truth = TRUE_RATIO * lift
        z = -special.ndtri(ALPHA / 2)
        return {"effect": delta.effect, "delta_se": delta.se, "naive_se": naive.se,
                "delta_wrong": wrong(delta, truth), "naive_wrong": np.abs(naive.effect - truth) > z * naive.se}

    none = in_batches(lambda rng, count: simulate(rng, count, 0.0), users, 7000 + 2 * case)
    some = in_batches(lambda rng, count: simulate(rng, count, 0.1), users, 7001 + 2 * case)
    spread = none["effect"].std(ddof=1)
    return {"users": users, "treatment_share": share, "true_ratio": TRUE_RATIO,
            "false_positive_delta": rate(none["delta_wrong"], at_most=ALPHA),
            "false_positive_naive": rate(none["naive_wrong"], at_most=ALPHA),
            "coverage_delta": rate(~some["delta_wrong"], at_least=1 - ALPHA),
            "coverage_naive": rate(~some["naive_wrong"], at_least=1 - ALPHA),
            "delta_se_over_real_spread": float(none["delta_se"].mean() / spread),
            "naive_se_over_real_spread": float(none["naive_se"].mean() / spread)}


def main() -> None:
    started, load = time.time(), os.getloadavg()
    gains = [(c, False) for c in CORRELATIONS] + [(0.7, True)]
    save("estimators", started, load, {
        "settings": {"alpha": ALPHA, "simulations": SIMULATIONS, "covariate_check_alpha": CHECK_ALPHA},
        "cuped": run_all(cuped_gain, [(i, *job) for i, job in enumerate(gains)]),
        "covariate_moved": run_all(covariate_moved_by_treatment, list(enumerate(MOVED))),
        "ratio": run_all(ratio_metric, [(i, users, share) for i, (users, share) in enumerate(
            (users, share) for users in (200, 1_000, 5_000) for share in (0.5, 0.1))]),
    })


if __name__ == "__main__":
    main()
