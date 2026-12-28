"""System tests for the What-if page (docs/whatif_replay_design.md, FR-11).

They need Google Chrome or Microsoft Edge, and are skipped when neither is installed.
"""
import pytest
from playwright.sync_api import expect

from dashboard import VERSION, open_browser, open_page, running_dashboard

API = "**/api/predict"


@pytest.fixture(scope="module")
def server(tmp_path_factory):
    with running_dashboard(tmp_path_factory.mktemp("whatif")) as address:
        yield address


@pytest.fixture(scope="module")
def browser():
    with open_browser() as opened:
        yield opened


@pytest.fixture
def page(server, browser):
    with open_page(browser, f"{server}/whatif.html") as tab:
        expect(tab.locator("#nav [aria-current=page]")).to_have_text("What-if")
        expect(tab.locator("#tdewpoint")).not_to_have_value("")
        yield tab


def test_form_is_filled_with_typical_values(page, server):
    summary = page.request.get(f"{server}/api/measurements/summary", params={
        "start": "2016-01-11T17:00:00", "end": "2016-05-27T18:00:00"}).json()["summary"]
    shown = page.evaluate("Object.fromEntries(numberInputs().map(i => [i.id, i.valueAsNumber]))")
    assert set(shown) == set(summary) - {"appliances_wh"}
    assert len(shown) == 25
    for field, value in shown.items():
        assert value == pytest.approx(summary[field]["mean"], abs=0.0501)


def test_prediction_is_shown_and_stored(page, server):
    page.fill("#t1", "30")
    page.fill("#timestamp", "2016-03-01T12:30")
    page.click("#predict")
    expect(page.locator("#result")).to_be_visible()
    expect(page.locator("#predicted-wh")).to_have_text("35.0")
    expect(page.locator("#model-version")).to_have_text(VERSION)
    stored = page.request.get(f"{server}/api/predictions").json()[0]
    assert stored["source"] == "whatif"
    assert stored["input_features"]["t1"] == 30
    assert stored["input_features"]["timestamp"] == "2016-03-01T12:30:00"


@pytest.mark.parametrize("field, value", [
    ("t1", ""), ("timestamp", ""), ("lights_wh", "-1"), ("rh_5", "101"),
])
def test_wrong_value_is_highlighted_and_not_sent(page, field, value):
    sent = []
    page.on("request", lambda request: sent.append(request.url))
    page.fill(f"#{field}", value)
    page.click("#predict")
    expect(page.locator("#message")).to_contain_text("Check the highlighted fields")
    assert page.locator("[aria-invalid=true]").evaluate_all("items => items.map(i => i.id)") == [field]
    expect(page.locator("#result")).to_be_hidden()
    assert sent == []


def test_text_cannot_be_typed_as_a_number(page):
    page.fill("#t1", "")
    page.locator("#t1").press_sequentially("abc")
    page.click("#predict")
    expect(page.locator("#t1")).to_have_attribute("aria-invalid", "true")


@pytest.mark.parametrize("status, body, message", [
    (503, {"detail": "model unavailable; run the training pipeline"}, "No trained model is available yet."),
    (503, {"detail": "prediction storage unavailable"}, "The prediction could not be stored. Try again."),
    (422, {"detail": [{"loc": ["body", "conditions", "t2"], "msg": "Input should be a finite number"}]},
     "t2: Input should be a finite number"),
])
def test_api_problems_hide_the_old_result(page, status, body, message):
    page.click("#predict")
    expect(page.locator("#result")).to_be_visible()
    page.route(API, lambda route: route.fulfill(status=status, json=body))
    page.click("#predict")
    expect(page.locator("#message")).to_have_text(message)
    expect(page.locator("#result")).to_be_hidden()
    expect(page.locator("#t2[aria-invalid]")).to_have_count(1 if status == 422 else 0)


def test_server_cannot_be_reached(page):
    page.route(API, lambda route: route.abort())
    page.click("#predict")
    expect(page.locator("#message")).to_have_text("The server is not responding. Try again.")


def test_typical_values_not_available(server, browser):
    with open_page(browser, f"{server}/history.html") as tab:
        tab.route("**/api/measurements/summary?*", lambda route: route.fulfill(status=503, json={"detail": "no data"}))
        tab.goto(f"{server}/whatif.html")
        expect(tab.locator("#message")).to_contain_text("Typical values could not be loaded")
