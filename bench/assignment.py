"""Is the hash as good as a coin, and does the split check catch lost users without crying wolf?"""
import os
import time

import numpy as np
from scipy.stats import chi2_contingency, kstest

from abtest.assign import position
from abtest.estimate import Sums, difference
from abtest.interval import fixed_width
from abtest.simulate import METRICS
from abtest.split import ALPHA, split_is_broken, split_p_value
from bench.common import SEED, rate, run_all, save

DAYS = 28
USERS_PER_DAY = 1_000
SPLIT_SIMULATIONS = 100_000  # only counts are drawn, so many are cheap
SALTS = 2_000
HASHED_USERS = 5_000


def split_check(case, share, lost):
    """Each treatment user goes missing with chance `lost`."""
    rng = np.random.default_rng([SEED, 8000 + case])
    shape = (SPLIT_SIMULATIONS, DAYS)
    assigned = rng.binomial(USERS_PER_DAY, share, shape)
    treatment = rng.binomial(assigned, 1 - lost).cumsum(axis=1)
    control = (USERS_PER_DAY - assigned).cumsum(axis=1)
    daily = split_p_value(control, treatment, share) < ALPHA
    valid = split_is_broken(control, treatment, share)
    limit = {"at_most": ALPHA} if lost == 0 else {}
    result = {"treatment_share": share, "lost": lost, "once_at_the_end": rate(daily[:, -1], **limit),
              "chi_square_every_day": rate(daily.any(axis=1), **limit), "always_valid": rate(valid[:, -1], **limit)}
    if valid[:, -1].mean() > 0.5:
        result["median_day_of_alarm"] = float(np.median(np.where(valid[:, -1], valid.argmax(axis=1) + 1, np.inf)))
    return result


def hash_batch(first, count):
    """The same users and outcomes every time. Only the experiment name changes."""
    y = METRICS["minutes"].draw(np.random.default_rng([SEED, 9000]), (HASHED_USERS,), 0.0)
    rows = []
    for k in range(first, first + count):
        treated = np.array([position(f"user-{u}", f"experiment-{k}/arm") < 0.5 for u in range(HASHED_USERS)])
        estimate = difference(Sums.of(y, member=~treated).at(0), Sums.of(y, member=treated).at(0))
        rows.append((treated, bool(np.abs(estimate.effect) > fixed_width(estimate))))
    return rows


def hashing():
    rows = [row for part in run_all(hash_batch, [(k, 100) for k in range(0, SALTS, 100)]) for row in part]
    treated = np.array([row[0] for row in rows])
    p_values = split_p_value((~treated).sum(axis=1), treated.sum(axis=1))
    pairs = []
    for a, b in zip(treated[::2], treated[1::2], strict=True):
        table = [[(a & b).sum(), (a & ~b).sum()], [(~a & b).sum(), (~a & ~b).sum()]]
        pairs.append(chi2_contingency(table, correction=False).pvalue < 0.05)
    return {"experiments": SALTS, "users": HASHED_USERS, "ids": "user-0, user-1, ...",
            "split_check_below_5_percent": rate(p_values < 0.05, at_most=0.05),
            "split_p_values_uniform_ks_p": float(kstest(p_values, "uniform").pvalue),
            "false_positive": rate([row[1] for row in rows], at_most=0.05),
            "pairs_of_experiments_dependent": rate(pairs, at_most=0.05),
            "same_arm_in_two_experiments": float((treated[::2] == treated[1::2]).mean())}


def main() -> None:
    started, load = time.time(), os.getloadavg()
    cases = [(share, lost) for share in (0.5, 0.1) for lost in (0.0, 0.01, 0.02, 0.05, 0.1)]
    save("assignment", started, load, {
        "settings": {"split_alpha": ALPHA, "split_simulations": SPLIT_SIMULATIONS, "days": DAYS,
                     "users_per_day": USERS_PER_DAY},
        "split": run_all(split_check, [(i, *case) for i, case in enumerate(cases)]),
        "hashing": hashing(),
    })


if __name__ == "__main__":
    main()
