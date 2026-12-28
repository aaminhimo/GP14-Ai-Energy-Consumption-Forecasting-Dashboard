"""System tests for the Alerts page (docs/alert_log_report_design.md, FR-15).

They need Google Chrome or Microsoft Edge, and are skipped when neither is installed.
"""
import pytest
from playwright.sync_api import expect

from dashboard import open_browser, open_page, running_dashboard


@pytest.fixture(scope="module")
def server(tmp_path_factory):
    with running_dashboard(tmp_path_factory.mktemp("alerts")) as address:
        yield address


@pytest.fixture(scope="module")
def browser():
    with open_browser() as opened:
        yield opened


@pytest.fixture
def page(server, browser):
    with open_page(browser, f"{server}/history.html") as tab:
        yield tab


@pytest.fixture(scope="module")
def alerts(server, browser):
    """Alerts from a replay of 12 January, 10:00 to 11:40, with a threshold of 50 Wh."""
    tab = browser.new_page()
    replay = tab.request.post(f"{server}/api/replay", data={
        "start_ts": "2016-01-12T10:00:00", "threshold_wh": 50}).json()["session_id"]
    for _ in range(10):
        assert tab.request.get(f"{server}/api/replay/{replay}/next").status == 200
    stored = tab.request.get(f"{server}/api/alerts").json()["alerts"]
    tab.close()
    assert stored
    return stored


def test_empty_alert_log(page, server):
    page.route("**/api/alerts?*", lambda route: route.fulfill(json={"count": 0, "alerts": []}))
    page.goto(f"{server}/alerts.html")
    expect(page.locator("#message")).to_contain_text("There are no alerts.")
    expect(page.locator("#log")).to_be_hidden()


def test_alert_log_shows_the_stored_alerts(page, server, alerts):
    page.click("#nav >> text=Alerts")
    rows = page.locator("#alert-rows tr")
    expect(rows).to_have_count(len(alerts))
    for index, alert in enumerate(alerts):
        time = rows.nth(index).locator("th").inner_text()
        kind, value, threshold, replay = rows.nth(index).locator("td").all_inner_texts()
        assert time == alert["reading_ts"].replace("T", " ")
        assert kind.lower().startswith(alert["kind"])
        assert float(value) == pytest.approx(alert["value_wh"], abs=0.0501)
        assert (float(threshold), int(replay)) == (50, alert["replay_session_id"])


def test_alert_log_period(page, server, alerts):
    page.goto(f"{server}/alerts.html")
    page.fill("#start", "2016-01-13")
    page.click("#show")
    expect(page.locator("#message")).to_contain_text("There are no alerts.")
    page.fill("#end", "2016-01-12")
    page.click("#show")
    expect(page.locator("#message")).to_have_text("The first date must not be after the last date.")
    page.fill("#start", "2016-01-12")
    page.click("#show")
    expect(page.locator("#alert-rows tr")).to_have_count(len(alerts))


def test_alert_log_show_more(page, server, alerts):
    page.route("**/api/alerts?*", lambda route: route.fulfill(json={
        "count": 150, "alerts": [alerts[0]] * (50 if "offset=100" in route.request.url else 100)}))
    page.goto(f"{server}/alerts.html")
    expect(page.locator("#alert-count")).to_have_text("150 alerts")
    page.click("#more")
    expect(page.locator("#alert-rows tr")).to_have_count(150)
    expect(page.locator("#more")).to_be_hidden()
