// What-if page (FR-11): fills the form with typical values, checks it,
// asks the prediction API and shows the answer.
const PLACES = [
  "Kitchen", "Living room", "Laundry room", "Office", "Bathroom",
  "Outside (north side)", "Ironing room", "Teenager's room", "Parents' room",
];
const WEATHER = [
  { field: "t_out", label: "Temperature (°C)" },
  { field: "rh_out", label: "Humidity (%)", min: 0, max: 100 },
  { field: "press_mm_hg", label: "Pressure (mm Hg)", min: 0 },
  { field: "windspeed", label: "Wind speed (m/s)", min: 0 },
  { field: "visibility", label: "Visibility (km)", min: 0 },
  { field: "tdewpoint", label: "Dew point (°C)" },
];
// The whole dataset. Its averages are the typical values.
const DATASET = { start: "2016-01-11T17:00:00", end: "2016-05-27T18:00:00" };
const byId = (id) => document.getElementById(id);

function numberInput(field, { min, max } = {}) {
  const input = document.createElement("input");
  input.type = "number";
  input.id = field;
  input.step = "any";
  input.required = true;
  if (min !== undefined) input.min = min;
  if (max !== undefined) input.max = max;
  return input;
}

function buildForm() {
  PLACES.forEach((place, index) => {
    const row = document.createElement("tr");
    const name = document.createElement("th");
    name.scope = "row";
    name.textContent = place;
    row.append(name);
    const inputs = [
      [numberInput(`t${index + 1}`), "temperature"],
      [numberInput(`rh_${index + 1}`, { min: 0, max: 100 }), "humidity"],
    ];
    for (const [input, kind] of inputs) {
      input.setAttribute("aria-label", `${place} ${kind}`);
      const cell = document.createElement("td");
      cell.append(input);
      row.append(cell);
    }
    byId("rooms").append(row);
  });
  for (const item of WEATHER) {
    const label = document.createElement("label");
    label.append(item.label, numberInput(item.field, item));
    byId("weather").append(label);
  }
}

const numberInputs = () => [...byId("whatif").querySelectorAll("input[type=number]")];

function showMessage(text, isError = false) {
  const line = byId("message");
  line.textContent = text;
  line.classList.toggle("error", isError);
  line.hidden = !text;
}

function fail(text) {
  byId("result").hidden = true;
  showMessage(text, true);
}

function mark(input, isInvalid) {
  if (isInvalid) input.setAttribute("aria-invalid", "true");
  else input.removeAttribute("aria-invalid");
}

async function fillTypicalValues() {
  let body;
  try {
    const response = await fetch(`/api/measurements/summary?${new URLSearchParams(DATASET)}`);
    if (!response.ok) throw new Error("no summary");
    body = await response.json();
  } catch {
    return showMessage("Typical values could not be loaded. Enter every value yourself.", true);
  }
  for (const input of numberInputs()) {
    const stats = body.summary[input.id];
    // Keep anything the user typed while the values were loading.
    if (stats && input.value === "") input.value = Number(stats.mean.toFixed(1));
  }
}

// Marks every wrong field and returns true when the form can be sent.
function checkForm() {
  const inputs = [byId("timestamp"), ...numberInputs()];
  for (const input of inputs) mark(input, !input.checkValidity());
  const first = inputs.find((input) => !input.checkValidity());
  first?.focus();
  return !first;
}

// A 422 reason is a text, or a list that names each rejected field.
function showRejected(detail) {
  if (!Array.isArray(detail)) return fail(typeof detail === "string" ? detail : "The request was not accepted.");
  for (const item of detail) {
    const input = byId(String(item.loc.at(-1)));
    if (input) mark(input, true);
  }
  fail(detail.map((item) => `${item.loc.at(-1)}: ${item.msg}`).join("; "));
}

async function predict() {
  if (!checkForm()) return fail("Check the highlighted fields. Every field needs a valid value.");
  const timestamp = byId("timestamp").value;
  const request = {
    timestamp: timestamp.length === 16 ? `${timestamp}:00` : timestamp,
    conditions: Object.fromEntries(numberInputs().map((input) => [input.id, input.valueAsNumber])),
  };

  showMessage("Predicting...");
  let response;
  let body;
  try {
    response = await fetch("/api/predict", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(request),
    });
    body = await response.json();
  } catch {
    return fail("The server is not responding. Try again.");
  }
  if (response.status === 422) return showRejected(body.detail);
  if (response.status === 503) {
    return fail(String(body.detail).startsWith("model unavailable")
      ? "No trained model is available yet."
      : "The prediction could not be stored. Try again.");
  }
  if (!response.ok) return fail("The server is not responding. Try again.");

  showMessage("");
  byId("predicted-wh").textContent = body.predicted_wh.toFixed(1);
  byId("model-version").textContent = body.model_version;
  byId("result").hidden = false;
}

byId("whatif").addEventListener("submit", async (event) => {
  event.preventDefault();
  const button = byId("predict");
  if (button.disabled) return;
  button.disabled = true;
  try {
    await predict();
  } finally {
    button.disabled = false;
  }
});

buildForm();
fillTypicalValues();
