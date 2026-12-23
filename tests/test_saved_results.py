"""The committed results must come from this code: run the quickest cases again and compare."""
import json

import pytest

from bench.assignment import split_check
from bench.common import RESULTS, wilson
from bench.estimators import covariate_moved_by_treatment

NEARLY = 2  # hits; the last digit of exp() and log() differs between machines


def saved(name, section):
    return json.loads((RESULTS / f"{name}.json").read_text())[section]


@pytest.mark.parametrize("case, share, lost", [(0, 0.5, 0.0), (3, 0.5, 0.05)])
def test_split_check_again(case, share, lost):
    again, before = split_check(case, share, lost), saved("assignment", "split")[case]
    for key in ("once_at_the_end", "chi_square_every_day", "always_valid"):
        assert again[key]["hits"] == pytest.approx(before[key]["hits"], abs=NEARLY)


def test_covariate_moved_by_treatment_again():
    again, before = covariate_moved_by_treatment(3, 0.2), saved("estimators", "covariate_moved")[3]
    assert before["covariate_moved"] == 0.2
    assert again["average_estimate"] == pytest.approx(before["average_estimate"], abs=1e-4)
    assert again["check_alarm"]["hits"] == pytest.approx(before["check_alarm"]["hits"], abs=NEARLY)


def test_wilson_interval_matches_statsmodels():
    from statsmodels.stats.proportion import proportion_confint
    for hits, total in [(0, 100), (5, 100), (4_950, 10_000), (100, 100)]:
        assert wilson(hits, total) == pytest.approx(proportion_confint(hits, total, method="wilson"))
