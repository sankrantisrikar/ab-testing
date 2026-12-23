"""Looking again and again: what it does to a fixed test, and what the always-valid method costs."""
import os
import time

import numpy as np
from scipy.stats import norm

from abtest.estimate import Sums, cuped, difference, ratio
from abtest.interval import always_valid_width, fixed_width
from abtest.power import users_needed
from abtest.simulate import METRICS, arms, before_and_after, sessions_and_clicks
from bench.common import SIMULATIONS, in_batches, rate, run_all, save

ALPHA = 0.05
LOOKS = (1, 2, 5, 10, 20, 50, 100)
LOOKS_SIMULATIONS = 40_000  # more than elsewhere, to compare with the exact answer
PLANNED = 10_000
HORIZON = 20_000  # keep looking to twice the planned size
FIRST_LOOKS = (100, 500, 2_000)
LIFT = 0.03  # planned effect for the cost study, on minutes watched


def exact_peeking_error(looks: int, alpha: float = ALPHA, points: int = 1201) -> float:
    """Chance that a z-test ever crosses its limit in equally spaced looks, by numerical integration.

    Carries the density of the running sum from look to look, keeping only paths that have not crossed yet.
    Shares no code with the simulation.
    """
    z = norm.ppf(1 - alpha / 2)
    grid = np.linspace(-z, z, points)
    weight = np.full(points, grid[1] - grid[0])
    weight[[0, -1]] /= 2
    density = norm.pdf(grid)
    for k in range(2, looks + 1):
        previous, now = grid * np.sqrt(k - 1), grid * np.sqrt(k)  # the sum after k looks has variance k
        density = np.sqrt(k) * norm.pdf(now[:, None] - previous[None, :]) @ (density * weight)
    return float(1 - (density * weight).sum())


def excludes(estimate, width, truth=0.0):
    return np.abs(estimate.effect - truth) > width


def both_arms(y, x, treated, day_starts):
    return Sums.of(y, x, ~treated, day_starts), Sums.of(y, x, treated, day_starts)


def number_of_looks():
    """The same simulated experiments, looked at more or less often. There is no effect."""
    starts = np.arange(0, PLANNED, PLANNED // 100)

    def simulate(rng, count):
        treated = arms(rng, (count, PLANNED), 0.5)
        y = METRICS["minutes"].draw(rng, treated.shape, 0.0)
        estimate = difference(*both_arms(y, None, treated, starts))
        return {"fixed": excludes(estimate, fixed_width(estimate, ALPHA)),
                "valid": excludes(estimate, always_valid_width(estimate, PLANNED, ALPHA))}

    seen = in_batches(simulate, PLANNED, 2000, LOOKS_SIMULATIONS)
    rows = []
    for looks in LOOKS:
        at = np.arange(100 // looks - 1, 100, 100 // looks)
        rows.append({"looks": looks, "fixed": rate(seen["fixed"][:, at].any(axis=1)),
                     "fixed_exact": exact_peeking_error(looks),
                     "always_valid": rate(seen["valid"][:, at].any(axis=1), at_most=ALPHA)})
    return rows


def always_valid_error(case, kind, share):
    """Chance that the always-valid interval is EVER wrong, looking every 100 users up to twice the plan."""
    starts = np.arange(0, HORIZON, 100)

    def simulate(rng, count):
        shape = (count, HORIZON)
        treated = arms(rng, shape, share)
        if kind == "cuped":
            x, y = before_and_after(rng, shape, 0.7)
            estimate = cuped(*both_arms(y, x, treated, starts))
        elif kind == "ratio":
            x, y = sessions_and_clicks(rng, shape)
            estimate = ratio(*both_arms(y, x, treated, starts))
        else:
            estimate = difference(*both_arms(METRICS[kind].draw(rng, shape, 0.0), None, treated, starts))
        wrong = excludes(estimate, always_valid_width(estimate, PLANNED, ALPHA))
        fixed = excludes(estimate, fixed_width(estimate, ALPHA))
        result = {f"from_{first}": wrong[:, first // 100 - 1:].any(axis=1) for first in FIRST_LOOKS}
        return result | {"fixed_from_500": fixed[:, 4:].any(axis=1)}

    seen = in_batches(simulate, HORIZON, 3000 + case)
    return {"metric": kind, "treatment_share": share, "fixed_from_500": rate(seen["fixed_from_500"]),
            **{key: rate(seen[key], at_most=ALPHA) for key in (f"from_{first}" for first in FIRST_LOOKS)}}


def cost(case, multiple, planned):
    """The true effect is `multiple` times the planned one. Look every 2% of the plan, up to six times the plan."""
    step = planned // 50
    starts, truth = np.arange(0, 6 * planned, step), multiple * LIFT * METRICS["minutes"].mean

    def simulate(rng, count):
        treated = arms(rng, (count, 6 * planned), 0.5)
        y = METRICS["minutes"].draw(rng, treated.shape, multiple * LIFT * treated)
        estimate = difference(*both_arms(y, None, treated, starts))
        width = always_valid_width(estimate, planned, ALPHA)
        crossed = excludes(estimate, width)
        first = np.where(crossed.any(axis=1), crossed.argmax(axis=1), -1)
        row = np.arange(count)
        return {"fixed": excludes(estimate, fixed_width(estimate, ALPHA))[:, 49],  # look 50 is the planned size
                "first": first, "effect_at_stop": estimate.effect[row, first],
                "covered_at_stop": ~excludes(estimate, width, truth)[row, first]}

    seen = in_batches(simulate, 6 * planned, 4000 + case)
    first = seen["first"]
    users = np.where(first >= 0, (first + 1) * step, np.inf)
    needed = float(np.quantile(users, 0.8, method="higher"))
    result = {
        "true_effect_over_planned": multiple, "true_effect": truth, "users_planned": planned,
        "fixed_power": rate(seen["fixed"]),
        "always_valid_power_same_users": rate(users <= planned),
        "always_valid_users_for_80_percent": needed if np.isfinite(needed) else None,
    }
    if np.isfinite(needed):
        stopped = users <= needed
        result |= {
            "average_users_when_capped_there": float(np.minimum(users, needed).mean()),
            "median_users": float(np.median(users)),
            "effect_at_stop_over_truth": float(seen["effect_at_stop"][stopped].mean() / truth) if truth else None,
            "covered_at_stop": rate(seen["covered_at_stop"][stopped], at_least=1 - ALPHA),
        }
    return result


def main() -> None:
    started, load = time.time(), os.getloadavg()
    planned = users_needed(LIFT * METRICS["minutes"].mean, METRICS["minutes"].sd)
    planned = int(np.ceil(planned / 100) * 100)
    kinds = [*METRICS, "cuped", "ratio"]
    errors = run_all(always_valid_error, [(i, kind, share) for i, (kind, share) in enumerate(
        (kind, share) for kind in kinds for share in (0.5, 0.1))])
    save("peeking", started, load, {
        "settings": {"alpha": ALPHA, "simulations": SIMULATIONS, "simulations_number_of_looks": LOOKS_SIMULATIONS,
                     "planned_users": PLANNED, "horizon": HORIZON,
                     "look_every": 100, "cost_metric": "minutes", "cost_planned_lift": LIFT},
        "number_of_looks": number_of_looks(),
        "always_valid_error": errors,
        "cost": run_all(cost, [(i, multiple, planned) for i, multiple in enumerate((0.0, 0.5, 1.0, 1.5, 2.0))]),
    })


if __name__ == "__main__":
    main()
