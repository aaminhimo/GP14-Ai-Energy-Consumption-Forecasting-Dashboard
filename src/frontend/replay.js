// Replay page (FR-12, FR-13, FR-14): starts a replay session, asks for the next
// reading every 600 / speed seconds, and draws it with its prediction.
const CHART_OPTIONS = {
  responsive: true,
  displaylogo: false,
  modeBarButtons: [["zoomIn2d", "zoomOut2d", "resetScale2d", "toImage"]],
};
const SERVER_DOWN = "The server is not responding. Press Resume to try again.";
const byId = (id) => document.getElementById(id);

// status: "not started", "running", "paused" or "finished"
let replay = { status: "not started" };

function showMessage(text, isError = false) {
  const line = byId("message");
  line.textContent = text;
  line.classList.toggle("error", isError);
  line.hidden = !text;
}

function setStatus(status) {
  replay.status = status;
  const active = status === "running" || status === "paused";
  byId("status").textContent = status;
  for (const id of ["start-ts", "speed", "threshold", "start"]) byId(id).disabled = active;
  byId("pause").disabled = !active;
  byId("stop").disabled = !active;
  byId("pause").textContent = status === "paused" ? "Resume" : "Pause";
}

async function send(path, method = "GET", body = undefined) {
  const response = await fetch(`/api/replay${path}`, {
    method,
    headers: body ? { "Content-Type": "application/json" } : {},
    body: body && JSON.stringify(body),
  });
  return { status: response.status, ok: response.ok, body: await response.json() };
}

// A 422 reason is a text from our API, or a list when a setting is rejected.
function reasonFrom({ status, body }) {
  if (status === 503) {
    const reason = String(body.detail);
    if (reason.startsWith("no data")) return "No data has been loaded yet.";
    if (reason.startsWith("model unavailable")) return "No trained model is available yet.";
    return "The replay could not be stored. Try again.";
  }
  if (typeof body.detail === "string") return body.detail;
  if (Array.isArray(body.detail)) return body.detail.map((item) => item.msg).join("; ");
  return "The request was not accepted.";
}

function drawEmptyChart() {
  const style = getComputedStyle(document.documentElement);
  const colour = (name) => style.getPropertyValue(name).trim();
  const line = (name, index) => ({
    type: "scatter", mode: "lines+markers", name, x: [], y: [],
    line: { width: 2, color: colour(`--series-${index}`) }, marker: { size: 5 },
    hovertemplate: "%{y:.1f} Wh",
  });
  const alerts = {
    type: "scatter", mode: "markers", name: "Alert", x: [], y: [],
    marker: { size: 13, symbol: "circle-open", color: "#b3261e", line: { width: 3 } },
    hovertemplate: "%{y:.1f} Wh",
  };
  const layout = {
    title: { text: "Appliance energy", x: 0.01, xanchor: "left", font: { size: 17 } },
    font: { family: "Arial, Helvetica, sans-serif", color: "#222222" },
    margin: { l: 64, r: 20, t: 48, b: 56 },
    hovermode: "x unified",
    showlegend: true,
    legend: { orientation: "h", x: 1, xanchor: "right", y: 1.02, yanchor: "bottom" },
    xaxis: { title: { text: "Time of the reading" }, type: "date", gridcolor: "#eceff2" },
    yaxis: { title: { text: "Wh per 10 minutes" }, gridcolor: "#eceff2", zeroline: false, rangemode: "tozero" },
  };
  byId("chart-replay").hidden = false;
  Plotly.newPlot(byId("chart-replay"), [line("Actual", 1), line("Predicted", 2), alerts], layout, CHART_OPTIONS);
}

function addReading({ reading, predicted_wh: predicted, alert }) {
  const chart = byId("chart-replay");
  Plotly.extendTraces(chart, { x: [[reading.ts], [reading.ts]], y: [[reading.appliances_wh], [predicted]] }, [0, 1]);
  replay.readings += 1;
  byId("reading-count").textContent = replay.readings;
  if (!alert) return;
  Plotly.extendTraces(chart, { x: [[reading.ts]], y: [[alert.value_wh]] }, [2]);
  replay.alerts += 1;
  byId("alert-count").textContent = replay.alerts;
  byId("alert").textContent = `Alert at ${reading.ts.replace("T", " ")}: ${alert.kind} energy `
    + `${alert.value_wh.toFixed(1)} Wh is above ${alert.threshold_wh} Wh.`;
  byId("alert").hidden = false;
}

function stopTimer() {
  clearTimeout(replay.timer);
}

function pauseAfterProblem(text) {
  stopTimer();
  setStatus("paused");
  showMessage(text, true);
}

// The next request is planned only after the answer, so two never overlap.
async function nextReading() {
  const current = replay;
  if (current.waiting) return;
  current.waiting = true;
  const asked = Date.now();
  const changes = current.changes;
  let answer;
  try {
    answer = await send(`/${current.id}/next`);
  } catch {
    answer = null;
  }
  current.waiting = false;
  if (current !== replay) return; // a new replay was started

  if (!answer) {
    if (current.status === "running") pauseAfterProblem(SERVER_DOWN);
    return;
  }
  if (answer.ok && answer.body.finished) {
    setStatus("finished");
    return showMessage("The replay has reached the end of the data.");
  }
  if (answer.ok) {
    addReading(answer.body); // also when Pause was pressed while waiting: the server has moved on
  } else if (current.status === "running" && current.changes === changes) {
    return pauseAfterProblem(reasonFrom(answer));
  } // otherwise the replay was paused and resumed while waiting, so it asks again
  if (current.status === "running") {
    current.timer = setTimeout(nextReading, Math.max(0, current.interval - (Date.now() - asked)));
  }
}

async function start(event) {
  event.preventDefault();
  if (byId("start").disabled) return;
  const inputs = [byId("start-ts"), byId("speed"), byId("threshold")];
  // The threshold must be above 0, which min="0" alone would still accept.
  const wrong = inputs.filter((input) => !input.checkValidity()
    || (input.id === "threshold" && input.valueAsNumber <= 0));
  for (const input of inputs) {
    if (wrong.includes(input)) input.setAttribute("aria-invalid", "true");
    else input.removeAttribute("aria-invalid");
  }
  if (wrong.length) return showMessage("Check the highlighted settings.", true);

  byId("start").disabled = true;
  const speed = byId("speed").valueAsNumber;
  let answer;
  try {
    answer = await send("", "POST", {
      start_ts: byId("start-ts").value, speed, threshold_wh: byId("threshold").valueAsNumber,
    });
  } catch {
    byId("start").disabled = false;
    return showMessage("The server is not responding. Try again.", true);
  }
  if (!answer.ok) {
    byId("start").disabled = false;
    return showMessage(reasonFrom(answer), true);
  }

  replay = { id: answer.body.session_id, interval: 600000 / speed, readings: 0, alerts: 0, changes: 0 };
  byId("reading-count").textContent = 0;
  byId("alert-count").textContent = 0;
  byId("alert").hidden = true;
  showMessage("");
  drawEmptyChart();
  setStatus("running");
  nextReading();
}

async function change(status) {
  stopTimer();
  replay.changes += 1;
  const before = replay.status;
  setStatus(status); // no further readings are requested from here on
  byId("pause").disabled = true;
  byId("stop").disabled = true;
  let answer;
  try {
    answer = await send(`/${replay.id}`, "PATCH", { status });
  } catch {
    answer = null;
  }
  if (!answer) {
    // Not sent: keep the replay paused here, so the user can try again.
    return pauseAfterProblem(SERVER_DOWN);
  }
  if (!answer.ok) {
    setStatus(answer.status === 404 || answer.status === 409 ? "finished" : before);
    return showMessage(reasonFrom(answer), true);
  }
  if (replay.status !== "finished" || status === "finished") setStatus(status);
  showMessage("");
  if (status === "running") nextReading();
}

byId("settings").addEventListener("submit", start);
byId("pause").addEventListener("click", () => change(replay.status === "paused" ? "running" : "paused"));
byId("stop").addEventListener("click", () => change("finished"));
