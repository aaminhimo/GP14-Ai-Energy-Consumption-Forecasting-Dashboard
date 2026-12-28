"""System tests for the Reports page (docs/alert_log_report_design.md, FR-16).

They need Google Chrome or Microsoft Edge, and are skipped when neither is installed.
"""
import csv

import pytest
from playwright.sync_api import expect

from dashboard import VERSION, open_browser, open_page, running_dashboard


@pytest.fixture(scope="module")
def server(tmp_path_factory):
    with running_dashboard(tmp_path_factory.mktemp("reports")) as address:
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


def show_report(page, server, start="2016-01-12", end="2016-01-13"):
    page.goto(f"{server}/reports.html")
    expect(page.locator("#message")).to_contain_text("range is outside the data")  # its first dates
    page.fill("#start", start)
    page.fill("#end", end)
    page.click("#show")
    expect(page.locator("#show")).to_be_enabled()


def test_report_matches_the_api(page, server, alerts):
    show_report(page, server)
    expect(page.locator("#report")).to_be_visible()
    body = page.request.get(f"{server}/api/reports/summary", params={
        "start": "2016-01-12T00:00:00", "end": "2016-01-13T23:50:00"}).json()
    energy = page.locator("#energy-rows tr")
    assert energy.nth(0).locator("td").first.inner_text() == str(body["count"]) == "288"
    assert float(energy.nth(1).locator("td").first.inner_text()) == pytest.approx(
        body["energy"]["total_wh"] / 1000, abs=0.0501)
    errors = page.locator("#error-rows tr")
    assert float(errors.nth(0).locator("td").first.inner_text()) == pytest.approx(body["metrics"]["mae"], abs=0.0501)
    expect(page.locator("#model-note")).to_contain_text(VERSION)
    drawn = page.evaluate("() => document.getElementById('chart-days').data[0].y")
    assert drawn == [day["total_wh"] / 1000 for day in body["days"]]
    expect(page.locator("#alert-rows tr")).to_have_count(min(len(alerts), 20))


def test_csv_export(page, server, alerts):
    show_report(page, server)
    with page.expect_download() as download:
        page.click("#export")
    assert download.value.suggested_filename == "energy-report-2016-01-12-to-2016-01-13.csv"
    with open(download.value.path(), encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file))
    assert [r["value"] for r in rows if r["item"] == "readings"] == ["288"]
    assert len([r for r in rows if r["section"] == "alert"]) == len(alerts)


@pytest.mark.parametrize("start, end, message", [
    ("2016-01-13", "2016-01-12", "The start date must not be after the end date."),
    ("", "2016-01-12", "Choose a start date and an end date."),
])
def test_invalid_report_period(page, server, start, end, message):
    show_report(page, server)
    expect(page.locator("#report")).to_be_visible()
    page.fill("#start", start)
    page.fill("#end", end)
    page.click("#show")
    expect(page.locator("#message")).to_have_text(message)
    expect(page.locator("#report")).to_be_hidden()
    expect(page.locator("#export")).to_be_hidden()


def test_report_without_a_model_or_data(page, server):
    body = page.request.get(f"{server}/api/reports/summary", params={
        "start": "2016-01-12T00:00:00", "end": "2016-01-13T23:50:00"}).json()
    body.update(model_version=None, metrics={"mae": None, "rmse": None, "r2": None},
                alerts={"count": 0, "readings": 0, "items": []})
    show_report(page, server)
    page.route("**/api/reports/summary?*", lambda route: route.fulfill(json=body))
    page.click("#show")
    expect(page.locator("#model-note")).to_have_text("No trained model is available, so there are no error values.")
    expect(page.locator("#error-rows td").first).to_have_text("Not available")
    expect(page.locator("#alert-table")).to_be_hidden()
    page.unroute("**/api/reports/summary?*")
    page.route("**/api/reports/summary?*", lambda route: route.fulfill(
        status=503, json={"detail": "no data loaded; run the ingestion job"}))
    page.click("#show")
    expect(page.locator("#message")).to_have_text("No data has been loaded yet.")
