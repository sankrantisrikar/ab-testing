"""One look at a size chosen in advance: false positives, coverage and power."""
import os
import time

import numpy as np
from scipy import special

from abtest.estimate import Sums, difference
from abtest.interval import fixed_width
from abtest.power import power, users_needed
from abtest.simulate import METRICS, arms
from bench.common import SIMULATIONS, in_batches, rate, run_all, save

ALPHA = 0.05
SHARES = (0.5, 0.1)
SIZES = (200, 1_000, 10_000)
LIFT = 0.10  # for coverage of a real effect
POWER_LIFTS = {"minutes": 0.03, "purchase": 0.20, "basket": 0.10, "spend": 0.30}


def pooled_t_width(control: Sums, treatment: Sums):
    """Baseline: the textbook t-test, which assumes both arms have the same variance."""
    n0, n1 = control.n, treatment.n
    spread = control.yy - control.y**2 / n0 + treatment.yy - treatment.y**2 / n1
    df = n0 + n1 - 2
    return special.stdtrit(df, 1 - ALPHA / 2) * np.sqrt(spread / df * (1 / n0 + 1 / n1))


def experiment(rng, count, users, metric, share, lift, treatment_noise=1.0):
    """Simulate `count` experiments and return one row per experiment."""
    m = METRICS[metric]
    treated = arms(rng, (count, users), share)
    y = m.draw(rng, treated.shape, lift * treated)
    if treatment_noise != 1:
        centre = m.mean * (1 + lift)
        y = np.where(treated, centre + treatment_noise * (y - centre), y)
    control, treatment = Sums.of(y, member=~treated).at(0), Sums.of(y, member=treated).at(0)
    estimate = difference(control, treatment)
    truth = lift * m.mean
    welch = fixed_width(estimate, ALPHA)
    return {
        "too_high": estimate.effect - welch > truth, "too_low": estimate.effect + welch < truth,
        "significant": np.abs(estimate.effect) > welch,
        "pooled_wrong": np.abs(estimate.effect - truth) > pooled_t_width(control, treatment),
    }


def calibration(case, metric, share, users, treatment_noise=1.0):
    def null(rng, count):
        return experiment(rng, count, users, metric, share, 0.0, treatment_noise)

    def real(rng, count):
        return experiment(rng, count, users, metric, share, LIFT, treatment_noise)

    none, some = in_batches(null, users, 2 * case), in_batches(real, users, 2 * case + 1)
    return {
        "metric": metric, "treatment_share": share, "users": users, "treatment_noise": treatment_noise,
        "false_positive": rate(none["significant"], at_most=ALPHA),
        "false_positive_pooled_t": rate(none["pooled_wrong"], at_most=ALPHA),
        "coverage": rate(~(some["too_high"] | some["too_low"]), at_least=1 - ALPHA),
        "interval_too_high": some["too_high"].mean(), "interval_too_low": some["too_low"].mean(),
    }


def treatment_sd(metric: str, lift: float) -> float:
    """The lift also changes the spread, except for minutes, where it only shifts the average."""
    m = METRICS[metric]
    if metric == "minutes":
        return m.sd
    if metric == "purchase":
        return float(np.sqrt(m.mean * (1 + lift) * (1 - m.mean * (1 + lift))))
    if metric == "basket":
        return m.sd * (1 + lift)
    return float(np.sqrt((m.sd**2 + m.mean**2) * (1 + lift) - (m.mean * (1 + lift)) ** 2))


def power_check(case, metric, share):
    lift, m = POWER_LIFTS[metric], METRICS[metric]
    sd1 = treatment_sd(metric, lift)
    users = users_needed(lift * m.mean, m.sd, share, sd_treatment=sd1)
    seen = in_batches(lambda rng, count: experiment(rng, count, users, metric, share, lift), users, 1000 + case)
    return {"metric": metric, "treatment_share": share, "lift": lift, "effect": lift * m.mean, "users": users,
            "power_planned": power(users, lift * m.mean, m.sd, share, sd_treatment=sd1),
            "power_simulated": rate(seen["significant"], at_least=0.8)}


def main() -> None:
    started, load = time.time(), os.getloadavg()
    cases = [(metric, share, users) for metric in METRICS for share in SHARES for users in SIZES]
    cases.append(("minutes", 0.1, 1_000, 2.0))  # the small arm is twice as noisy
    save("fixed", started, load, {
        "settings": {"alpha": ALPHA, "simulations": SIMULATIONS, "lift_for_coverage": LIFT,
                     "skewness": {k: m.skewness for k, m in METRICS.items()}},
        "calibration": run_all(calibration, [(i, *case) for i, case in enumerate(cases)]),
        "power": run_all(power_check, [(i, metric, share) for i, (metric, share) in enumerate(
            (metric, share) for metric in METRICS for share in (0.5, 0.2))]),
    })


if __name__ == "__main__":
    main()
