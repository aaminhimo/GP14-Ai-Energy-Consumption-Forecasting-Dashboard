// Comparison page (FR-09, FR-10): asks the comparison API for one period,
// then draws actual and predicted energy and fills the error table.
const CHART_OPTIONS = {
  responsive: true,
  displaylogo: false,
  modeBarButtons: [["zoomIn2d", "zoomOut2d", "resetScale2d", "toImage"]],
};
const SERIES = [
  { field: "actual_wh", label: "Actual" },
  { field: "predicted_wh", label: "Predicted" },
];
const METRICS = [
  { field: "mae", label: "MAE", unit: "Wh", digits: 1, meaning: "Average size of the error. Lower is better." },
  { field: "rmse", label: "RMSE", unit: "Wh", digits: 1, meaning: "Like MAE, but large errors count more. Lower is better." },
  { field: "r2", label: "R²", unit: "–", digits: 3, meaning: "Share of the variation the model explains. Closer to 1 is better." },
];
const byId = (id) => document.getElementById(id);

function showMessage(text, isError = false) {
  const line = byId("message");
  line.textContent = text;
  line.classList.toggle("error", isError);
  line.hidden = !text;
}

function clearResults() {
  Plotly.purge(byId("chart-compare"));
  byId("chart-compare").hidden = true;
  byId("error-rows").replaceChildren();
  byId("model-version").textContent = "";
  byId("errors").hidden = true;
}

function fail(text) {
  clearResults();
  showMessage(text, true);
}

function checkInputs(start, end) {
  if (!start || !end) return "Choose a start date and an end date.";
  if (start > end) return "The start date must not be after the end date.";
  return "";
}

// A 422 reason is a text from our API, or a list when FastAPI rejects a parameter.
function reasonFrom(body) {
  if (typeof body.detail === "string") return body.detail;
  if (Array.isArray(body.detail)) return body.detail.map((item) => item.msg).join("; ");
  return "The request was not accepted.";
}

// A 503 has three causes: no data, no model, or predictions that cannot be stored.
function unavailableReason(body) {
  const reason = reasonFrom(body);
  if (reason.startsWith("no data")) return "No data has been loaded yet.";
  if (reason.startsWith("model unavailable")) return "No trained model is available yet.";
  return "The predictions could not be read or stored. Try again.";
}

function drawChart(points) {
  const style = getComputedStyle(document.documentElement);
  const times = points.map((point) => point.timestamp);
  const traces = SERIES.map((series, index) => ({
    type: "scatter",
    mode: "lines",
    name: series.label,
    x: times,
    y: points.map((point) => point[series.field]),
    line: { width: 2, color: style.getPropertyValue(`--series-${index + 1}`).trim() },
    hovertemplate: "%{y:.1f} Wh",
  }));
  const layout = {
    title: { text: "Appliance energy", x: 0.01, xanchor: "left", font: { size: 17 } },
    font: { family: "Arial, Helvetica, sans-serif", color: "#222222" },
    margin: { l: 64, r: 20, t: 48, b: 56 },
    hovermode: "x unified",
    showlegend: true,
    legend: { orientation: "h", x: 1, xanchor: "right", y: 1.02, yanchor: "bottom" },
    xaxis: { title: { text: "Time" }, type: "date", gridcolor: "#eceff2" },
    yaxis: { title: { text: "Wh per 10 minutes" }, gridcolor: "#eceff2", zeroline: false },
  };
  const box = byId("chart-compare");
  box.hidden = false;
  Plotly.react(box, traces, layout, CHART_OPTIONS);
}

function fillErrors(metrics, modelVersion) {
  const rows = METRICS.map((metric) => {
    const value = metrics[metric.field];
    const row = document.createElement("tr");
    const name = document.createElement("th");
    name.scope = "row";
    name.textContent = metric.label;
    row.append(name);
    for (const text of [value === null ? "Not available" : value.toFixed(metric.digits), metric.unit, metric.meaning]) {
      const cell = document.createElement("td");
      cell.textContent = text;
      row.append(cell);
    }
    row.lastElementChild.className = "text";
    return row;
  });
  byId("error-rows").replaceChildren(...rows);
  byId("model-version").textContent = modelVersion;
  byId("errors").hidden = false;
}

function notesFor(body) {
  const notes = [];
  if (body.downsampled) {
    notes.push(`Showing ${body.points.length.toLocaleString("en")} of ${body.count.toLocaleString("en")} readings. The error values use all of them.`);
  }
  if (body.includes_training_data) {
    notes.push("This period includes data the model was trained on, so the errors may look better than they are on new data.");
  } else if (body.includes_training_data === null) {
    notes.push("It is not known whether the model was trained on this period.");
  }
  return notes.join(" ");
}

async function showPeriod() {
  const start = byId("start").value;
  const end = byId("end").value;
  const problem = checkInputs(start, end);
  if (problem) return fail(problem);

  const query = new URLSearchParams({ start: `${start}T00:00:00`, end: `${end}T23:50:00` });

  showMessage("Loading...");
  let response;
  let body;
  try {
    response = await fetch(`/api/compare?${query}`);
    body = await response.json();
  } catch {
    return fail("The server is not responding. Try again.");
  }
  if (response.status === 422) return fail(reasonFrom(body));
  if (response.status === 503) return fail(unavailableReason(body));
  if (!response.ok) return fail("The server is not responding. Try again.");
  if (body.count === 0) return fail("There is nothing to compare for this period.");

  clearResults();
  drawChart(body.points);
  fillErrors(body.metrics, body.model_version);
  showMessage(notesFor(body));
}

// The button is disabled while loading, so an old answer cannot replace a newer one.
async function submit(event) {
  event?.preventDefault();
  const button = byId("show");
  if (button.disabled) return;
  button.disabled = true;
  try {
    await showPeriod();
  } finally {
    button.disabled = false;
  }
}

byId("controls").addEventListener("submit", submit);
submit();
