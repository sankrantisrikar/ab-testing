"""Each demo scenario again and again with new users, so that one lucky example cannot mislead."""
import os
import time

import numpy as np

from abtest.experiment import DAYS, SCENARIOS, run_scenario
from bench.common import rate, run_all, save

RUNS = 2_000
FIRST_SEED = 10_000  # the page only offers seeds below this


def middle_day(days) -> float | None:
    """The day by which half of all runs had stopped, or None if fewer than half did."""
    day = float(np.median([np.inf if d is None else d for d in days]))
    return day if np.isfinite(day) else None


def batch(key, first, count):
    rows = []
    for seed in range(first, first + count):
        run = run_scenario(key, seed)
        rows.append({"split": run["day_split_alarm"], "covariate": run["day_covariate_alarm"], **{
            name: {k: a[k] for k in ("day_peeking_stops", "day_valid_stops", "fixed_at_the_end", "verdict")}
            for name, a in run["analyses"].items()}})
    return rows


def summary(key: str) -> dict:
    parts = run_all(batch, [(key, first, 100) for first in range(FIRST_SEED, FIRST_SEED + RUNS, 100)])
    rows = [row for part in parts for row in part]
    result = {"split_alarm": rate([r["split"] is not None for r in rows]),
              "split_day": middle_day(r["split"] for r in rows),
              "covariate_alarm": rate([r["covariate"] is not None for r in rows]), "analyses": {}}
    for name in SCENARIOS[key].analyses:
        runs = [r[name] for r in rows]
        result["analyses"][name] = {
            "peeking_stops": rate([r["day_peeking_stops"] is not None for r in runs]),
            "peeking_day": middle_day(r["day_peeking_stops"] for r in runs),
            "one_look_at_the_end": rate([r["fixed_at_the_end"] for r in runs]),
            "valid_stops": rate([r["day_valid_stops"] is not None for r in runs]),
            "valid_day": middle_day(r["day_valid_stops"] for r in runs),
            "valid_says_better": rate([r["verdict"][-1] == "better" for r in runs]),
            "valid_says_worse": rate([r["verdict"][-1] == "worse" for r in runs]),
        }
    return result


def main() -> None:
    started, load = time.time(), os.getloadavg()
    save("scenarios", started, load, {"settings": {"runs": RUNS, "days": DAYS},
                                      "scenarios": {key: summary(key) for key in SCENARIOS}})


if __name__ == "__main__":
    main()
