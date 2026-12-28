// History page (FR-03, FR-04): asks the measurements API for one period,
// then draws the charts and fills the summary table.
const CHART_IDS = ["energy", "temperature", "humidity"];
const CHART_OPTIONS = {
  responsive: true,
  displaylogo: false,
  modeBarButtons: [["zoomIn2d", "zoomOut2d", "resetScale2d", "toImage"]],
};
const byId = (id) => document.getElementById(id);

// The ticked charts and the variables each one needs.
function selectedCharts() {
  const room = byId("room").value;
  const roomName = byId("room").selectedOptions[0].textContent;
  const charts = [
    {
      id: "energy", title: "Energy", axis: "Wh per 10 minutes", unit: "Wh",
      series: [
        { field: "appliances_wh", label: "Appliances", row: "Appliances" },
        { field: "lights_wh", label: "Lights", row: "Lights" },
      ],
    },
    {
      id: "temperature", title: "Temperature", axis: "Temperature (°C)", unit: "°C",
      series: [
        { field: `t${room}`, label: roomName, row: `${roomName} temperature` },
        { field: "t_out", label: "Outdoor", row: "Outdoor temperature" },
      ],
    },
    {
      id: "humidity", title: "Humidity", axis: "Humidity (%)", unit: "%",
      series: [
        { field: `rh_${room}`, label: roomName, row: `${roomName} humidity` },
        { field: "rh_out", label: "Outdoor", row: "Outdoor humidity" },
      ],
    },
  ];
  return charts.filter((chart) => byId(`show-${chart.id}`).checked);
}

function showMessage(text, isError = false) {
  const line = byId("message");
  line.textContent = text;
  line.classList.toggle("error", isError);
  line.hidden = !text;
}

function clearResults() {
  for (const id of CHART_IDS) {
    Plotly.purge(byId(`chart-${id}`));
    byId(`chart-${id}`).hidden = true;
  }
  byId("summary-rows").replaceChildren();
  byId("summary").hidden = true;
}

function fail(text) {
  clearResults();
  showMessage(text, true);
}

function checkInputs(start, end, charts) {
  if (!start || !end) return "Choose a start date and an end date.";
  if (start > end) return "The start date must not be after the end date.";
  if (!charts.length) return "Choose at least one variable.";
  return "";
}

// A 422 reason is a text from our API, or a list when FastAPI rejects a parameter.
function reasonFrom(body) {
  if (typeof body.detail === "string") return body.detail;
  if (Array.isArray(body.detail)) return body.detail.map((item) => item.msg).join("; ");
  return "The request was not accepted.";
}

function drawChart(chart, points) {
  const style = getComputedStyle(document.documentElement);
  const times = points.map((point) => point.timestamp);
  const traces = chart.series.map((series, index) => ({
    type: "scatter",
    mode: "lines",
    name: series.label,
    x: times,
    y: points.map((point) => point[series.field]),
    line: { width: 2, color: style.getPropertyValue(`--series-${index + 1}`).trim() },
    hovertemplate: `%{y:.1f} ${chart.unit}`,
  }));
  const layout = {
    title: { text: chart.title, x: 0.01, xanchor: "left", font: { size: 17 } },
    font: { family: "Arial, Helvetica, sans-serif", color: "#222222" },
    margin: { l: 64, r: 20, t: 48, b: 56 },
    hovermode: "x unified",
    showlegend: true,
    legend: { orientation: "h", x: 1, xanchor: "right", y: 1.02, yanchor: "bottom" },
    xaxis: { title: { text: "Time" }, type: "date", gridcolor: "#eceff2" },
    yaxis: { title: { text: chart.axis }, gridcolor: "#eceff2", zeroline: false },
  };
  const box = byId(`chart-${chart.id}`);
  box.hidden = false;
  Plotly.react(box, traces, layout, CHART_OPTIONS);
}

function fillSummary(charts, summary) {
  const rows = charts.flatMap((chart) => chart.series.map((series) => {
    const stats = summary[series.field];
    const row = document.createElement("tr");
    const name = document.createElement("th");
    name.scope = "row";
    name.textContent = series.row;
    row.append(name);
    for (const text of [stats.min.toFixed(1), stats.mean.toFixed(1), stats.max.toFixed(1), chart.unit]) {
      const cell = document.createElement("td");
      cell.textContent = text;
      row.append(cell);
    }
    return row;
  }));
  byId("summary-rows").replaceChildren(...rows);
  byId("summary").hidden = false;
}

async function showPeriod() {
  const start = byId("start").value;
  const end = byId("end").value;
  const charts = selectedCharts();
  const problem = checkInputs(start, end, charts);
  if (problem) return fail(problem);

  const query = new URLSearchParams({
    start: `${start}T00:00:00`,
    end: `${end}T23:50:00`,
    fields: charts.flatMap((chart) => chart.series.map((series) => series.field)).join(","),
  });

  showMessage("Loading...");
  let response;
  let body;
  try {
    response = await fetch(`/api/measurements?${query}`);
    body = await response.json();
  } catch {
    return fail("The server is not responding. Try again.");
  }
  if (response.status === 422) return fail(reasonFrom(body));
  if (response.status === 503) return fail("No data has been loaded yet.");
  if (!response.ok) return fail("The server is not responding. Try again.");
  if (body.count === 0) return fail("There is no data for this period.");

  clearResults();
  for (const chart of charts) drawChart(chart, body.points);
  fillSummary(charts, body.summary);
  showMessage(body.downsampled
    ? `Showing ${body.points.length.toLocaleString("en")} of ${body.count.toLocaleString("en")} readings. The summary uses all of them.`
    : "");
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
