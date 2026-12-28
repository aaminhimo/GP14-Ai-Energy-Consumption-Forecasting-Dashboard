// Navigation bar shared by every page.
// Set "ready" to false to show a page that is not built yet as disabled.
const PAGES = [
  { name: "History", file: "history.html", ready: true },
  { name: "Comparison", file: "compare.html", ready: true },
  { name: "What-if", file: "whatif.html", ready: true },
  { name: "Replay", file: "replay.html", ready: true },
  { name: "Alerts", file: "alerts.html", ready: true },
  { name: "Reports", file: "reports.html", ready: true },
];

function buildNav() {
  const current = window.location.pathname.split("/").pop();
  const list = document.createElement("ul");
  for (const page of PAGES) {
    const entry = document.createElement(page.ready ? "a" : "span");
    entry.textContent = page.name;
    if (page.ready) {
      entry.href = page.file;
      if (page.file === current) entry.setAttribute("aria-current", "page");
    } else {
      entry.setAttribute("aria-disabled", "true");
      entry.title = "Not available yet";
    }
    const item = document.createElement("li");
    item.append(entry);
    list.append(item);
  }
  document.getElementById("nav").append(list);
}

buildNav();
