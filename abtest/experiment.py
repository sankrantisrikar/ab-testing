"""Run one simulated experiment day by day, and record what each method would have said each evening."""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

import numpy as np

from .estimate import Estimate, Sums, covariate_difference, cuped, difference, ratio, ratio_ignoring_users
from .interval import always_valid_width, fixed_width
from .power import smallest_effect
from .simulate import METRICS, arms, before_and_after, sessions_and_clicks
from .split import ALPHA as SPLIT_ALPHA
from .split import split_evidence, split_is_broken

DAYS = 28
ALPHA = 0.05
COVARIATE_ALPHA = 0.001
FIRST_LOOK = 500  # users; before this, no method is allowed to decide
MINUTES = METRICS["minutes"]


@dataclass(frozen=True)
class Users:
    """One value per user, in order of arrival. x is the second number: past behaviour, or sessions."""
    treated: np.ndarray
    y: np.ndarray
    x: np.ndarray
    recorded: np.ndarray  # False if the user was assigned but never reached the data


@dataclass(frozen=True)
class Scenario:
    title: str
    lesson: str
    users_per_day: int
    true_effect: float
    make: Callable[[np.random.Generator, int, float], Users]
    analyses: tuple[str, ...] = ("plain", "cuped")
    unit: str = "minutes per user"
    seed: int = 1  # The run shown first, picked by hand as a clear example. bench/scenarios.py runs 2,000 others.


ANALYSES: dict[str, tuple[str, Callable[[Sums, Sums], Estimate]]] = {
    "plain": ("Plain difference", difference),
    "cuped": ("CUPED: adjusted by past behaviour", cuped),
    "ratio": ("Delta method: users are the unit", ratio),
    "naive": ("Naive: every session counts as independent", ratio_ignoring_users),
}


def _viewers(rng, n, effect, correlation=0.7, covariate_push=0.0):
    treated = arms(rng, (n,), 0.5)
    before, during = before_and_after(rng, (n,), correlation)
    y = MINUTES.mean + MINUTES.sd * during + effect * treated
    return Users(treated, y, MINUTES.mean + MINUTES.sd * (before + covariate_push * treated), np.ones(n, bool))


def _wrong_covariate(rng, n, effect):
    """The 'before' numbers were collected after the start, so the new page raised them too."""
    return _viewers(rng, n, effect, covariate_push=0.4)


def _lost_users(rng, n, effect):
    """The new page fails to record one in six of the lighter viewers. The page itself changes nothing."""
    users = _viewers(rng, n, effect)
    lost = users.treated & (users.x < MINUTES.mean) & (rng.random(n) < 1 / 6)
    return Users(users.treated, users.y, users.x, ~lost)


def _clicks(rng, n, effect):
    treated = arms(rng, (n,), 0.5)
    sessions, clicks = sessions_and_clicks(rng, (n,), 0.0)
    return Users(treated, clicks, sessions, np.ones(n, bool))


SCENARIOS = {
    "works": Scenario("The new page works", "The new page adds 0.6 minutes per user.", 400, 0.6, _viewers, seed=26),
    "nothing": Scenario("The new page does nothing", "Both arms get the same thing. Any \"win\" is a false alarm.",
                        400, 0.0, _viewers, seed=257),
    "small": Scenario("A smaller effect", "The new page adds 0.4 minutes. Past behaviour predicts much of the noise "
                      "(correlation 0.7).", 400, 0.4, _viewers, seed=8),
    "leak": Scenario("The \"past\" data is not from the past", "The new page adds 0.4 minutes. But the past behaviour "
                     "was measured after the start, so the page changed it too.", 400, 0.4, _wrong_covariate, seed=6),
    "lost": Scenario("Some users go missing", "The new page does nothing, but it fails to record one in six of the "
                     "lighter viewers.", 1000, 0.0, _lost_users, seed=6),
    "clicks": Scenario("Clicks per session", "No effect. Users were assigned, but each has several sessions, and "
                       "sessions of one user are alike.", 100, 0.0, _clicks, ("ratio", "naive"), "clicks per session",
                       seed=20),
}


def first_day(flags: np.ndarray) -> int | None:
    """Day number, starting at 1, of the first True."""
    return int(np.argmax(flags)) + 1 if flags.any() else None


def verdicts(estimate: Estimate, width: np.ndarray, open_for_decisions: np.ndarray) -> list[str]:
    """The rule: stop the first evening the always-valid interval excludes zero, and keep that answer."""
    words, decided = [], None
    for day in range(len(width)):
        if not open_for_decisions[day]:
            words.append("too early")
            continue
        if decided is None and abs(estimate.effect[day]) > width[day]:
            decided = "better" if estimate.effect[day] > 0 else "worse"
        last = day == len(width) - 1
        words.append(decided or ("no clear difference" if last else "keep running"))
    return words


def analyse(name: str, control: Sums, treatment: Sums, planned: int) -> dict:
    title, estimator = ANALYSES[name]
    estimate = estimator(control, treatment)
    ordinary, valid = fixed_width(estimate, ALPHA), always_valid_width(estimate, planned, ALPHA)
    ready = estimate.n >= FIRST_LOOK
    return {
        "title": title, "effect": estimate.effect, "fixed": ordinary, "valid": valid,
        "verdict": verdicts(estimate, valid, ready),
        "day_peeking_stops": first_day(ready & (np.abs(estimate.effect) > ordinary)),
        "day_valid_stops": first_day(ready & (np.abs(estimate.effect) > valid)),
        "fixed_at_the_end": bool(np.abs(estimate.effect[-1]) > ordinary[-1]),
    }


def run_scenario(key: str, seed: int) -> dict:
    scenario = SCENARIOS[key]
    planned = DAYS * scenario.users_per_day  # users assigned; fixed before any data
    rng = np.random.default_rng([seed, list(SCENARIOS).index(key)])
    users = scenario.make(rng, planned, scenario.true_effect)
    starts = np.arange(0, planned, scenario.users_per_day)
    control = Sums.of(users.y, users.x, ~users.treated & users.recorded, starts)
    treatment = Sums.of(users.y, users.x, users.treated & users.recorded, starts)
    result = {
        "scenario": key, "seed": seed, "title": scenario.title, "lesson": scenario.lesson, "unit": scenario.unit,
        "true_effect": scenario.true_effect, "planned": planned, "users_per_day": scenario.users_per_day,
        "first_look": FIRST_LOOK, "control": control.n, "treatment": treatment.n,
        "split_evidence": split_evidence(control.n, treatment.n), "split_limit": 1 / SPLIT_ALPHA,
        "day_split_alarm": first_day(split_is_broken(control.n, treatment.n)),
        "day_covariate_alarm": None,
        "analyses": {name: analyse(name, control, treatment, planned) for name in scenario.analyses},
    }
    if "cuped" in scenario.analyses:
        moved = covariate_difference(control, treatment)
        alarm = (moved.n >= FIRST_LOOK) & (np.abs(moved.effect) > always_valid_width(moved, planned, COVARIATE_ALPHA))
        result["day_covariate_alarm"] = first_day(alarm)
        result["smallest_effect"] = smallest_effect(planned, MINUTES.sd)
    return result


def plain(value):
    """NumPy values to JSON values. Infinity becomes null: there is no interval yet."""
    if isinstance(value, dict):
        return {key: plain(item) for key, item in value.items()}
    if isinstance(value, list | tuple | np.ndarray):
        return [plain(item) for item in value]
    if isinstance(value, np.bool_ | bool):
        return bool(value)
    if isinstance(value, np.integer):
        return int(value)
    if isinstance(value, float | np.floating):
        return float(f"{value:.6g}") if np.isfinite(value) else None
    return value
