"""System tests for the History page (ST-01 to ST-08 in docs/history_dashboard_design.md).

They need Google Chrome or Microsoft Edge, and are skipped when neither is installed.
"""
import json
import threading
import time
from pathlib import Path

import pytest
import uvicorn
from playwright.sync_api import Error, expect, sync_playwright
from sqlalchemy.orm import Session

from src.backend.app.api.measurements import get_session
from src.backend.app.db import make_engine
from src.backend.app.main import app
from src.backend.ingest.loader import IngestionJob

SAMPLE = Path(__file__).resolve().parents[2] / "data" / "sample" / "energydata_sample.csv"
START, END = "2016-01-12", "2016-01-13"
CHARTS = ["energy", "temperature", "humidity"]
API = "**/api/measurements?*"


@pytest.fixture(scope="module")
def server(tmp_path_factory):
    engine = make_engine(f"sqlite:///{(tmp_path_factory.mktemp('db') / 'system.db').as_posix()}")
    IngestionJob(SAMPLE, engine).run()

    def session():
        with Session(engine) as s:
            yield s

    app.dependency_overrides[get_session] = session
    running = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=0, log_level="warning"))
    thread = threading.Thread(target=running.run, daemon=True)
    thread.start()
    deadline = time.monotonic() + 15
    while not running.started:
        assert thread.is_alive() and time.monotonic() < deadline, "the test server did not start"
        time.sleep(0.05)
    port = running.servers[0].sockets[0].getsockname()[1]
    yield f"http://127.0.0.1:{port}"
    running.should_exit = True
    thread.join(timeout=10)
    app.dependency_overrides.clear()
    engine.dispose()


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as p:
        for channel in ("chrome", "msedge"):
            try:
                opened = p.chromium.launch(channel=channel)
                break
            except Error:
                continue
        else:
            pytest.skip("Google Chrome or Microsoft Edge is needed for the system tests")
        yield opened
        opened.close()


@pytest.fixture
def page(server, browser):
    tab = browser.new_page()
    script_errors = []
    tab.on("pageerror", lambda error: script_errors.append(str(error)))
    tab.goto(server)
    expect(tab.locator("#show")).to_be_enabled()
    yield tab
    tab.close()
    assert script_errors == []


def show(page, start=START, end=END):
    page.fill("#start", start)
    page.fill("#end", end)
    page.click("#show")
    expect(page.locator("#show")).to_be_enabled()


def show_sample(page):
    show(page)
    for chart in CHARTS:
        expect(page.locator(f"#chart-{chart} .main-svg").first).to_be_visible()


def expect_cleared(page, message):
    expect(page.locator("#message")).to_have_text(message)
    for chart in CHARTS:
        expect(page.locator(f"#chart-{chart}")).to_be_hidden()
    expect(page.locator("#summary")).to_be_hidden()


def traces(page, chart):
    return page.evaluate(
        "id => document.getElementById(id).data.map(t => ({name: t.name, x: t.x, y: t.y}))",
        f"chart-{chart}",
    )


def api(page, server, fields):
    response = page.request.get(f"{server}/api/measurements", params={
        "start": f"{START}T00:00:00", "end": f"{END}T23:50:00", "fields": fields})
    assert response.status == 200
    return response.json()


def test_st01_navigation_bar(page):
    assert page.url.endswith("/history.html")
    assert page.locator("#nav li").all_inner_texts() == [
        "History", "Comparison", "What-if", "Replay", "Alerts", "Reports"]
    expect(page.locator("#nav [aria-current=page]")).to_have_text("History")


def test_st02_charts_cover_the_chosen_range(page):
    show_sample(page)
    for chart in CHARTS:
        drawn = traces(page, chart)
        assert len(drawn) == 2
        for trace in drawn:
            assert trace["x"][0] == f"{START}T00:00:00"
            assert trace["x"][-1] == f"{END}T23:50:00"
            assert len(trace["x"]) == len(trace["y"]) == 288


def test_st03_summary_matches_the_api(page, server):
    show_sample(page)
    fields = ["appliances_wh", "lights_wh", "t1", "t_out", "rh_1", "rh_out"]
    summary = api(page, server, ",".join(fields))["summary"]
    rows = page.locator("#summary-rows tr")
    expect(rows).to_have_count(len(fields))
    for index, field in enumerate(fields):
        shown = [float(text) for text in rows.nth(index).locator("td").all_inner_texts()[:3]]
        expected = [summary[field][name] for name in ("min", "mean", "max")]
        assert shown == pytest.approx(expected, abs=0.0501)


def test_st04_changing_the_room(page, server):
    page.select_option("#room", label="Bathroom")
    show_sample(page)
    points = api(page, server, "t5,rh_5")["points"]
    for chart, field in (("temperature", "t5"), ("humidity", "rh_5")):
        room = traces(page, chart)[0]
        assert room["name"] == "Bathroom"
        assert room["y"] == [point[field] for point in points]


def test_st05_unticked_chart_is_not_shown(page):
    show_sample(page)
    page.uncheck("#show-humidity")
    show(page)
    expect(page.locator("#chart-humidity")).to_be_hidden()
    expect(page.locator("#chart-energy")).to_be_visible()
    expect(page.locator("#summary-rows tr")).to_have_count(4)
    assert "humidity" not in page.locator("#summary-rows").inner_text()


@pytest.mark.parametrize("start, end, charts, message", [
    (END, START, CHARTS, "The start date must not be after the end date."),
    ("", END, CHARTS, "Choose a start date and an end date."),
    (START, END, [], "Choose at least one variable."),
])
def test_st06_invalid_choices_send_no_request(page, start, end, charts, message):
    show_sample(page)
    sent = []
    page.on("request", lambda request: sent.append(request.url))
    for chart in CHARTS:
        page.set_checked(f"#show-{chart}", chart in charts)
    show(page, start, end)
    expect_cleared(page, message)
    assert sent == []


@pytest.mark.parametrize("status, body, message", [
    (422, {"detail": "range is outside the data"}, "range is outside the data"),
    (422, {"detail": [{"msg": "Input should be a valid datetime"}]}, "Input should be a valid datetime"),
    (503, {"detail": "no data loaded"}, "No data has been loaded yet."),
    (200, {"count": 0, "downsampled": False, "points": [], "summary": {}},
     "There is no data for this period."),
])
def test_st07_api_problems_clear_the_charts(page, status, body, message):
    show_sample(page)
    page.route(API, lambda route: route.fulfill(status=status, json=body))
    show(page)
    expect_cleared(page, message)


def test_st07_server_cannot_be_reached(page):
    show_sample(page)
    page.route(API, lambda route: route.abort())
    show(page)
    expect_cleared(page, "The server is not responding. Try again.")


def test_st08_downsampling_message(page, server):
    body = api(page, server, "appliances_wh,lights_wh,t1,t_out,rh_1,rh_out")
    body.update(count=19735, downsampled=True)
    page.route(API, lambda route: route.fulfill(status=200, body=json.dumps(body),
                                                content_type="application/json"))
    show_sample(page)
    expect(page.locator("#message")).to_have_text(
        "Showing 288 of 19,735 readings. The summary uses all of them.")
