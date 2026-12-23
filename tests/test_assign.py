"""Assignment must be stable, fair and unrelated between experiments."""
import subprocess
import sys

import numpy as np
import pytest

from abtest.assign import assign, position

USERS = [f"user-{i}" for i in range(20_000)]


def test_known_answers_never_change():
    """If these change, every running experiment is reshuffled."""
    first_digits = 0xbe8207e78208abb3  # printf 'salt:user-1' | shasum -a 256 | cut -c1-16
    assert position("user-1", "salt") == pytest.approx(first_digits / 2**64, abs=1e-15)
    c, t = "control", "treatment"
    assert [assign(f"user-{i}", "new-home-page") for i in range(6)] == [c, c, c, t, c, t]


def test_same_answer_in_another_process():
    """Python's own hash() would fail this: it changes at every start."""
    code = "from abtest.assign import position; print(repr(position('user-7', 'x')))"
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True).stdout
    assert float(out) == position("user-7", "x")


@pytest.mark.parametrize("share", [0.5, 0.1])
def test_share_is_respected(share):
    seen = np.mean([assign(u, "home", share) == "treatment" for u in USERS])
    assert abs(seen - share) < 4 * np.sqrt(share * (1 - share) / len(USERS))


def test_two_experiments_are_unrelated():
    same = np.mean([assign(u, "a") == assign(u, "b") for u in USERS])
    assert abs(same - 0.5) < 0.015


def test_raising_exposure_moves_nobody():
    small = {u: assign(u, "home", exposure=0.1) for u in USERS}
    large = {u: assign(u, "home", exposure=0.6) for u in USERS}
    inside = [u for u in USERS if small[u]]
    assert 0.08 * len(USERS) < len(inside) < 0.12 * len(USERS)
    assert all(large[u] == small[u] for u in inside)
    treated = np.mean([small[u] == "treatment" for u in inside])
    assert abs(treated - 0.5) < 0.05  # exposure and arm are independent


def test_bad_settings_are_refused():
    for bad in ({"treatment_share": 0}, {"treatment_share": 1}, {"exposure": 1.1}):
        with pytest.raises(ValueError):
            assign("u", "e", **bad)
