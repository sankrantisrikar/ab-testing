"""Drive the live page and, once recorded, the static replay."""

import functools
import http.server
import re
import threading
from pathlib import Path

import pytest

playwright = pytest.importorskip("playwright.sync_api")
REPLAY = Path(__file__).resolve().parent.parent / "docs" / "demo"
READY = "body[data-state=ready]"
SLOW = 60_000
STEPS = [  # day and verdict at each step of the guided demo
    ("6", "Keep running"),
    ("15", "Stop: the new page is better"),
    ("10", "Keep running"),
    ("28", "No clear difference"),
    ("15", "Stop: the new page is better"),
    ("28", "Do not use this adjustment"),
    ("18", "Do not use this result"),
    ("28", "No clear difference"),
]


@pytest.fixture(scope="module")
def browser():
    with playwright.sync_playwright() as p:
        for options in ({}, {"channel": "chrome"}):
            try:
                browser = p.chromium.launch(**options)
                break
            except playwright.Error:
                continue
        else:
            pytest.skip("no browser installed")
        yield browser
        browser.close()


@pytest.fixture(scope="module")
def replay_link():
    if not (REPLAY / "replay.json").exists():
        pytest.skip("not recorded yet: make record")

    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *args):
            pass

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=REPLAY.parent))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}/demo/"
    server.shutdown()
    server.server_close()


@pytest.fixture(params=[(1366, 850), (390, 844)], ids=["desktop", "phone"])
def page(browser, request):
    width, height = request.param
    page = browser.new_page(viewport={"width": width, "height": height}, reduced_motion="reduce")
    page.set_default_timeout(SLOW)
    page.problems = []
    page.on("pageerror", lambda error: page.problems.append(str(error)))
    yield page
    page.close()
    assert not page.problems


def open_ready(page, link):
    page.goto(link)
    page.wait_for_selector(READY)


def no_sideways_scroll(page):
    return page.evaluate("document.documentElement.scrollWidth <= innerWidth")


def test_opens_at_the_top_and_fits(page, link):
    open_ready(page, link)
    assert page.evaluate("scrollY") == 0 and no_sideways_scroll(page)
    assert page.locator("#replay-notice").is_hidden()


def test_day_slider_moves_every_part_of_the_page(page, link):
    open_ready(page, link)
    parts = ["#verdict", "#facts", "#log", "#effect-plot svg", "#split-plot svg"]
    before = [page.locator(part).inner_html() for part in parts]
    page.locator("#day").focus()
    page.keyboard.press("Home")
    assert page.locator("#day-text").inner_text() == "1"
    assert "Too early" in page.locator("#verdict").inner_text()
    assert all(page.locator(part).inner_html() != old for part, old in zip(parts, before, strict=True))


def test_changing_the_analysis_changes_the_answer(page, link):
    open_ready(page, link)
    page.locator("#scenario").select_option("clicks")
    page.wait_for_function("document.querySelector('#analysis').value === 'ratio'")
    page.wait_for_selector(READY)
    assert "No clear difference" in page.locator("#verdict").inner_text()
    page.locator("#analysis").select_option("naive")
    assert "better" in page.locator("#verdict").inner_text()
    assert "a false alarm" in page.locator("#log").inner_text()
    page.locator("#numbers summary").click()
    assert page.locator("#table tbody tr").count() == 28 and no_sideways_scroll(page)


def walk_the_guide(page, live):
    page.get_by_role("button", name="Guided demo").click()
    for number, (day, expected) in enumerate(STEPS, start=1):
        page.get_by_text(f"Step {number} of {len(STEPS)}").wait_for()
        page.wait_for_selector(READY)
        assert page.locator("#day-text").inner_text() == day, f"step {number}"
        assert expected in page.locator("#verdict").inner_text(), f"step {number}"
        assert no_sideways_scroll(page)
        assert live or (
            "Recorded replay" in page.locator("#guide-count").inner_text()
            and page.locator("#replay-notice").bounding_box()["y"] == pytest.approx(0, abs=1)
        )
        page.locator("#guide-next:enabled").click()
    assert page.locator("#guide").is_hidden()


def test_guided_demo_live(page, link):
    open_ready(page, link)
    walk_the_guide(page, live=True)


def test_guided_demo_replay(page, replay_link):
    page.goto(replay_link)
    assert page.locator("#replay-notice").is_visible()
    page.wait_for_selector(READY)
    assert page.evaluate("scrollY") == 0
    assert page.locator("#redraw").is_disabled()
    walk_the_guide(page, live=False)


def test_guided_demo_with_motion_and_slow_answers(browser, link):
    """Every request takes 0.7 s more, and the days pass one by one."""
    page = browser.new_page()
    page.set_default_timeout(SLOW)

    def delay(route):
        page.wait_for_timeout(700)
        route.continue_()

    page.route("**/api/*", delay)
    open_ready(page, link)
    walk_the_guide(page, live=True)
    page.close()


def test_play_can_be_paused(browser, link):
    page = browser.new_page()
    page.set_default_timeout(SLOW)
    open_ready(page, link)
    page.get_by_role("button", name="Play").click()
    page.get_by_role("button", name="Pause").click()
    day = page.locator("#day-text").inner_text()
    page.wait_for_timeout(500)
    assert page.locator("#day-text").inner_text() == day != "28"
    page.close()


def test_slow_answers_never_replace_newer_ones(browser, link):
    """Delay the first choice so it arrives after the second one."""
    page = browser.new_page()
    page.set_default_timeout(SLOW)
    open_ready(page, link)

    def delay(route):
        page.wait_for_timeout(1500)
        route.continue_()

    page.route(re.compile("scenario=nothing"), delay)
    page.locator("#scenario").select_option("nothing")
    page.locator("#scenario").select_option("lost")
    page.wait_for_selector(READY)
    page.wait_for_timeout(3000)
    assert "fails to record" in page.locator("#lesson").inner_text()
    page.close()


def test_server_problem_is_explained_and_recoverable(browser, link):
    page = browser.new_page()
    page.set_default_timeout(SLOW)
    open_ready(page, link)
    page.route("**/api/run*", lambda route: route.fulfill(status=500, json={"error": "Something broke."}))
    page.locator("#scenario").select_option("nothing")
    page.wait_for_selector("body[data-state=error]")
    assert "Something broke. Choose an experiment again" in page.locator("#problem").inner_text()
    page.unroute("**/api/run*")
    page.locator("#scenario").select_option("lost")
    page.wait_for_selector(READY)
    assert page.locator("#problem").is_hidden()
    page.close()
