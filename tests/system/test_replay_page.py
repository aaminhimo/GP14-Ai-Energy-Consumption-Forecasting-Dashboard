"""System tests for the Replay page (docs/whatif_replay_design.md, FR-12, FR-13, FR-14).

They need Google Chrome or Microsoft Edge, and are skipped when neither is installed.
"""
import pytest
from playwright.sync_api import expect

from dashboard import open_browser, open_page, running_dashboard

NEXT = "**/api/replay/*/next"


@pytest.fixture(scope="module")
def server(tmp_path_factory):
    with running_dashboard(tmp_path_factory.mktemp("replay")) as address:
        yield address


@pytest.fixture(scope="module")
def browser():
    with open_browser() as opened:
        yield opened


@pytest.fixture
def page(server, browser):
    with open_page(browser, f"{server}/replay.html") as tab:
        expect(tab.locator("#nav [aria-current=page]")).to_have_text("Replay")
        yield tab
        if tab.locator("#stop").is_enabled():
            tab.click("#stop")


def start(page, time="2016-01-12T10:00", speed=600, threshold=5000):
    page.fill("#start-ts", time)
    page.fill("#speed", str(speed))
    page.fill("#threshold", str(threshold))
    page.click("#start")


def traces(page):
    return page.evaluate(
        "() => document.getElementById('chart-replay').data.map(t => ({name: t.name, x: [...t.x], y: [...t.y]}))")


def wait_for_readings(page, count):
    page.wait_for_function("n => Number(document.getElementById('reading-count').textContent) >= n", arg=count)


def test_chart_grows_with_actual_and_predicted_values(page, server):
    start(page)
    expect(page.locator("#status")).to_have_text("running")
    wait_for_readings(page, 3)
    page.click("#stop")
    expect(page.locator("#status")).to_have_text("finished")
    actual, predicted, alerts = traces(page)
    points = page.request.get(f"{server}/api/measurements", params={
        "start": "2016-01-12T10:00:00", "end": "2016-01-12T12:00:00", "fields": "appliances"}).json()["points"]
    count = len(actual["x"])
    assert actual["x"] == predicted["x"] == [p["timestamp"] for p in points[1:count + 1]]
    assert actual["y"] == [p["appliances_wh"] for p in points[1:count + 1]]
    assert predicted["y"] == pytest.approx([p["appliances_wh"] + 5 for p in points[:count]])
    assert alerts["x"] == []


def test_settings_are_locked_during_a_replay(page):
    start(page)
    expect(page.locator("#pause")).to_be_enabled()
    for field in ("#start-ts", "#speed", "#threshold", "#start"):
        expect(page.locator(field)).to_be_disabled()
    page.click("#stop")
    for field in ("#start-ts", "#speed", "#threshold", "#start"):
        expect(page.locator(field)).to_be_enabled()
    expect(page.locator("#pause")).to_be_disabled()


def test_pause_and_resume_without_gaps_or_repeats(page):
    start(page)
    wait_for_readings(page, 2)
    page.click("#pause")
    expect(page.locator("#pause")).to_have_text("Resume")
    expect(page.locator("#pause")).to_be_enabled()
    page.wait_for_timeout(200)  # an answer that was already on its way
    before = traces(page)[0]["x"]
    page.wait_for_timeout(1500)
    assert traces(page)[0]["x"] == before
    page.click("#pause")
    wait_for_readings(page, len(before) + 2)
    times = traces(page)[0]["x"]
    minutes = page.evaluate("times => times.map(t => new Date(t) / 60000)", times)
    assert all(later - earlier == 10 for earlier, later in zip(minutes, minutes[1:]))


def test_stop_sends_no_more_requests(page):
    start(page)
    wait_for_readings(page, 1)
    page.click("#stop")
    expect(page.locator("#start")).to_be_enabled()
    page.wait_for_timeout(200)
    sent = []
    page.on("request", lambda request: sent.append(request.url))
    page.wait_for_timeout(1500)
    assert sent == []


def test_end_of_the_data(page):
    start(page, "2016-01-14T16:40")  # the last reading of the sample is 16:50
    expect(page.locator("#message")).to_have_text("The replay has reached the end of the data.")
    expect(page.locator("#status")).to_have_text("finished")
    assert traces(page)[0]["x"] == ["2016-01-14T16:50:00"]


def test_alert_banner_and_marker(page):
    start(page, threshold=10)
    expect(page.locator("#alert")).to_contain_text("is above 10 Wh")
    page.click("#stop")
    actual, _, alerts = traces(page)
    assert alerts["x"] and set(alerts["x"]) <= set(actual["x"])
    expect(page.locator("#alert-count")).to_have_text(str(len(alerts["x"])))
    start(page)  # a new replay clears the banner
    expect(page.locator("#alert")).to_be_hidden()


@pytest.mark.parametrize("settings, field", [
    ({"speed": 0}, "speed"), ({"speed": 601}, "speed"), ({"speed": 1.5}, "speed"),
    ({"threshold": 0}, "threshold"), ({"time": ""}, "start-ts"),
])
def test_invalid_settings_send_no_request(page, settings, field):
    sent = []
    page.on("request", lambda request: sent.append(request.url))
    start(page, **settings)
    expect(page.locator("#message")).to_have_text("Check the highlighted settings.")
    expect(page.locator(f"#{field}")).to_have_attribute("aria-invalid", "true")
    assert sent == []


def test_start_outside_the_data(page):
    start(page, "2017-01-01T00:00")
    expect(page.locator("#message")).to_contain_text("start time must be from")
    expect(page.locator("#start")).to_be_enabled()
    expect(page.locator("#status")).to_have_text("not started")


def test_no_model(page):
    page.route("**/api/replay", lambda route: route.fulfill(
        status=503, json={"detail": "model unavailable; run the training pipeline"}))
    start(page)
    expect(page.locator("#message")).to_have_text("No trained model is available yet.")


def test_lost_connection_pauses_and_can_resume(page):
    start(page)
    wait_for_readings(page, 1)
    page.route(NEXT, lambda route: route.abort())
    expect(page.locator("#message")).to_have_text("The server is not responding. Press Resume to try again.")
    expect(page.locator("#status")).to_have_text("paused")
    shown = len(traces(page)[0]["x"])
    page.unroute(NEXT)
    page.click("#pause")
    wait_for_readings(page, shown + 1)
    expect(page.locator("#message")).to_be_hidden()
