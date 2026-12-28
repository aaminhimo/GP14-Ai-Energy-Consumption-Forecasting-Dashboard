// Reports page (FR-16): trends, prediction errors and alerts for one period,
// with a CSV file of the same report.
const CHART_OPTIONS = {
  responsive: true,
  displaylogo: false,
  modeBarButtons: [["zoomIn2d", "zoomOut2d", "resetScale2d", "toImage"]],
};
const MAX_ALERT_ROWS = 20;
const byId = (id) => document.getElementById(id);
const oneDecimal = (value) => value.toLocaleString("en", { minimumFractionDigits: 1, maximumFractionDigits: 1 });

function showMessage(text, isError = false) {
  const line = byId("message");
  line.textContent = text;
  line.classList.toggle("error", isError);
  line.hidden = !text;
}

function fail(text) {
  byId("report").hidden = true;
  byId("export").hidden = true;
  showMessage(text, true);
}

// A 422 reason is a text from our API, or a list when FastAPI rejects a parameter.
function reasonFrom(body) {
  if (typeof body.detail === "string") return body.detail;
  if (Array.isArray(body.detail)) return body.detail.map((item) => item.msg).join("; ");
  return "The request was not accepted.";
}

function fillTable(id, rows, textColumn) {
  byId(id).replaceChildren(...rows.map((values) => {
    const row = document.createElement("tr");
    values.forEach((value, index) => {
      const cell = document.createElement(index === 0 ? "th" : "td");
      if (index === 0) cell.scope = "row";
      if (index === textColumn) cell.className = "text";
      cell.textContent = value;
      row.append(cell);
    });
    return row;
  }));
}

function drawDays(days) {
  const style = getComputedStyle(document.documentElement);
  Plotly.react(byId("chart-days"), [{
    type: "bar",
    x: days.map((day) => day.date),
    y: days.map((day) => day.total_wh / 1000),
    marker: { color: style.getPropertyValue("--series-1").trim() },
    hovertemplate: "%{x|%d %b %Y}: %{y:.2f} kWh<extra></extra>",
  }], {
    title: { text: "Energy per day", x: 0.01, xanchor: "left", font: { size: 17 } },
    font: { family: "Arial, Helvetica, sans-serif", color: "#222222" },
    margin: { l: 64, r: 20, t: 48, b: 56 },
    xaxis: { title: { text: "Date" }, type: "date", tickformat: "%d %b", ...(days.length < 8 && { dtick: 86400000 }) },
    yaxis: { title: { text: "kWh" }, gridcolor: "#eceff2" },
  }, CHART_OPTIONS);
}

function modelNote(body) {
  if (body.model_version === null) return "No trained model is available, so there are no error values.";
  const version = `Model version: ${body.model_version}.`;
  if (body.includes_training_data) {
    return `${version} This period includes data the model was trained on, so the errors may look better than they are on new data.`;
  }
  if (body.includes_training_data === null) {
    return `${version} It is not known whether the model was trained on this period.`;
  }
  return version;
}

function alertNote({ count, readings, items }) {
  if (count === 0) return "No alerts are logged for this period. Alerts are only created during a replay.";
  let note = `${count.toLocaleString("en")} logged for ${readings.toLocaleString("en")} different readings.`;
  if (items.length > MAX_ALERT_ROWS) note += ` The newest ${MAX_ALERT_ROWS} are shown; the CSV file has all of them.`;
  return note;
}

function fillReport(body) {
  const { energy, metrics, alerts } = body;
  byId("report").hidden = false;
  fillTable("energy-rows", [
    ["Readings", body.count.toLocaleString("en"), "–"],
    ["Total", oneDecimal(energy.total_wh / 1000), "kWh"],
    ["Mean", oneDecimal(energy.mean_wh), "Wh per 10 minutes"],
    ["Lowest", oneDecimal(energy.min_wh), "Wh per 10 minutes"],
    ["Highest", oneDecimal(energy.max_wh), "Wh per 10 minutes"],
  ]);
  drawDays(body.days);
  const shown = (value, digits) => (value === null ? "Not available" : value.toFixed(digits));
  fillTable("error-rows", [
    ["MAE", shown(metrics.mae, 1), "Wh"],
    ["RMSE", shown(metrics.rmse, 1), "Wh"],
    ["R²", shown(metrics.r2, 3), "–"],
  ]);
  byId("model-note").textContent = modelNote(body);
  byId("alert-note").textContent = alertNote(alerts);
  byId("alert-table").hidden = alerts.count === 0;
  fillTable("alert-rows", alerts.items.slice(0, MAX_ALERT_ROWS).map((alert) => [
    alert.reading_ts.replace("T", " "),
    alert.kind === "actual" ? "Actual energy" : "Predicted energy",
    alert.value_wh.toFixed(1),
    String(alert.threshold_wh),
  ]), 1);
}

async function showReport() {
  const start = byId("start").value;
  const end = byId("end").value;
  if (!start || !end) return fail("Choose a start date and an end date.");
  if (start > end) return fail("The start date must not be after the end date.");
  const query = new URLSearchParams({ start: `${start}T00:00:00`, end: `${end}T23:50:00` });

  showMessage("Loading...");
  let response;
  let body;
  try {
    response = await fetch(`/api/reports/summary?${query}`);
    body = await response.json();
  } catch {
    return fail("The server is not responding. Try again.");
  }
  if (response.status === 422) return fail(reasonFrom(body));
  if (response.status === 503 && String(body.detail).startsWith("no data")) return fail("No data has been loaded yet.");
  if (!response.ok) return fail("The report could not be created. Try again.");
  if (body.count === 0) return fail("There is nothing to report for this period.");

  fillReport(body);
  byId("export").href = `/api/reports/summary?${query}&format=csv`;
  byId("export").hidden = false;
  showMessage("");
}

// The button is disabled while loading, so an old answer cannot replace a newer one.
async function submit(event) {
  event?.preventDefault();
  const button = byId("show");
  if (button.disabled) return;
  button.disabled = true;
  try {
    await showReport();
  } finally {
    button.disabled = false;
  }
}

byId("controls").addEventListener("submit", submit);
submit();
