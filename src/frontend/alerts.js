// Alerts page (FR-15): lists the stored alerts, newest reading first.
const PAGE_SIZE = 100;
const byId = (id) => document.getElementById(id);
let period = {};

function showMessage(text, isError = false) {
  const line = byId("message");
  line.textContent = text;
  line.classList.toggle("error", isError);
  line.hidden = !text;
}

function fail(text) {
  byId("log").hidden = true;
  byId("alert-rows").replaceChildren();
  showMessage(text, true);
}

// A 422 reason is a text from our API, or a list when FastAPI rejects a parameter.
function reasonFrom(body) {
  if (typeof body.detail === "string") return body.detail;
  if (Array.isArray(body.detail)) return body.detail.map((item) => item.msg).join("; ");
  return "The request was not accepted.";
}

function rowFor(alert) {
  const row = document.createElement("tr");
  const time = document.createElement("th");
  time.scope = "row";
  time.textContent = alert.reading_ts.replace("T", " ");
  row.append(time);
  const kind = alert.kind === "actual" ? "Actual energy" : "Predicted energy";
  for (const text of [kind, alert.value_wh.toFixed(1), String(alert.threshold_wh), String(alert.replay_session_id)]) {
    const cell = document.createElement("td");
    cell.textContent = text;
    row.append(cell);
  }
  row.children[1].className = "text";
  return row;
}

async function load(offset) {
  const query = new URLSearchParams({ ...period, limit: PAGE_SIZE, offset });
  let response;
  let body;
  try {
    response = await fetch(`/api/alerts?${query}`);
    body = await response.json();
  } catch {
    return fail("The server is not responding. Try again.");
  }
  if (response.status === 422) return fail(reasonFrom(body));
  if (!response.ok) return fail("The alert log could not be read. Try again.");

  if (offset === 0) byId("alert-rows").replaceChildren();
  byId("alert-rows").append(...body.alerts.map(rowFor));
  const shown = byId("alert-rows").children.length;
  byId("alert-count").textContent = body.count === 1 ? "1 alert" : `${body.count.toLocaleString("en")} alerts`;
  byId("more").hidden = shown >= body.count;
  byId("log").hidden = body.count === 0;
  showMessage(body.count === 0
    ? "There are no alerts. Start a replay to check readings against a threshold." : "");
}

// The buttons are disabled while loading, so an old answer cannot replace a newer one.
async function run(offset) {
  if (byId("show").disabled) return;
  byId("show").disabled = byId("more").disabled = true;
  try {
    await load(offset);
  } finally {
    byId("show").disabled = byId("more").disabled = false;
  }
}

function submit(event) {
  event?.preventDefault();
  const start = byId("start").value;
  const end = byId("end").value;
  if (start && end && start > end) return fail("The first date must not be after the last date.");
  period = {};
  if (start) period.start = `${start}T00:00:00`;
  if (end) period.end = `${end}T23:50:00`;
  run(0);
}

byId("controls").addEventListener("submit", submit);
byId("more").addEventListener("click", () => run(byId("alert-rows").children.length));
submit();
