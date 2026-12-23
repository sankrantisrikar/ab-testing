import json
import urllib.error
import urllib.request

import pytest

from abtest.evidence import calibration, repeated
from abtest.experiment import SCENARIOS


def get(url):
    with urllib.request.urlopen(url, timeout=30) as answer:
        return answer.status, answer.read()


def test_run_and_page(link):
    status, body = get(link + "api/run?scenario=works&seed=3")
    assert status == 200 and json.loads(body)["seed"] == 3
    assert b"<title>A/B Testing" in get(link)[1]


@pytest.mark.parametrize("path, status", [
    ("api/run?scenario=nope&seed=1", 400), ("api/run?scenario=works", 400), ("api/run?scenario=works&seed=x", 400),
    ("api/run?scenario=works&seed=-1", 400), ("api/run?scenario=works&seed=99999999", 400),
    ("../server.py", 404), ("%2e%2e/server.py", 404), ("missing.js", 404)])
def test_bad_requests_are_refused(link, path, status):
    with pytest.raises(urllib.error.HTTPError) as problem:
        get(link + path)
    assert problem.value.code == status and "error" in json.loads(problem.value.read())


def test_the_page_shows_the_saved_results():
    rows = [row for group in calibration()["groups"] for row in group["rows"]]
    assert len(rows) == 11 and all(row["low"] <= row["rate"] <= row["high"] for row in rows)
    assert repeated()["scenarios"].keys() == SCENARIOS.keys()
