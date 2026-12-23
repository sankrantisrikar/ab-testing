"""The day-by-day run: decisions, warnings, and the facts the guided demo states."""
import json

import numpy as np
import pytest

from abtest.estimate import Estimate
from abtest.experiment import DAYS, SCENARIOS, plain, run_scenario, verdicts


@pytest.fixture(scope="module")
def runs():
    return {key: run_scenario(key, s.seed) for key, s in SCENARIOS.items()}


def decide(effects, width=1.0, ready=None):
    effects = np.asarray(effects, dtype=float)
    e = Estimate(effects, np.ones_like(effects), effects, effects)
    ready = np.ones(len(effects), bool) if ready is None else np.array(ready)
    return verdicts(e, np.full(len(effects), width), ready)


def test_a_decision_is_kept_once_made():
    assert decide([0, 2, 0, -2]) == ["keep running", "better", "better", "better"]
    assert decide([0, -2, 0]) == ["keep running", "worse", "worse"]
    assert decide([0, 0, 0]) == ["keep running", "keep running", "no clear difference"]


def test_nothing_is_decided_before_the_first_look():
    assert decide([5, 5, 5], ready=[False, False, True]) == ["too early", "too early", "better"]


def test_same_seed_same_run_and_other_seed_other_run():
    a, b, c = (plain(run_scenario("works", seed)) for seed in (4, 4, 5))
    assert a == b and a != c


def test_every_run_can_be_sent_as_json(runs):
    for run in runs.values():
        text = json.dumps(plain(run), allow_nan=False)
        assert len(json.loads(text)["control"]) == DAYS


def test_adding_later_days_does_not_change_earlier_ones(runs):
    """No look into the future: the first days depend only on the first users."""
    from abtest.estimate import Sums, difference
    scenario = SCENARIOS["works"]
    rng = np.random.default_rng([scenario.seed, 0])
    users = scenario.make(rng, DAYS * scenario.users_per_day, scenario.true_effect)
    first = slice(0, 5 * scenario.users_per_day)
    y, t = users.y[first], users.treated[first]
    early = difference(Sums.of(y[~t]).at(0), Sums.of(y[t]).at(0))
    assert runs["works"]["analyses"]["plain"]["effect"][4] == pytest.approx(early.effect)


def test_facts_told_in_the_demo(runs):
    works, nothing, small, leak, lost, clicks = (runs[k] for k in SCENARIOS)
    assert works["analyses"]["plain"]["day_valid_stops"] == 15
    assert nothing["analyses"]["plain"]["day_peeking_stops"] == 8
    assert nothing["analyses"]["plain"]["effect"][7] > 0
    assert nothing["analyses"]["plain"]["day_valid_stops"] is None
    assert not nothing["analyses"]["plain"]["fixed_at_the_end"]
    assert small["analyses"]["plain"]["day_valid_stops"] is None and small["analyses"]["cuped"]["day_valid_stops"] == 15
    assert leak["day_covariate_alarm"] == 2 and leak["analyses"]["cuped"]["verdict"][-1] == "worse"
    assert lost["day_split_alarm"] < lost["analyses"]["plain"]["day_valid_stops"]
    assert clicks["analyses"]["naive"]["verdict"][-1] == "better"
    assert clicks["analyses"]["ratio"]["verdict"][-1] == "no clear difference"
    assert all(run["day_split_alarm"] is None for key, run in runs.items() if key != "lost")
