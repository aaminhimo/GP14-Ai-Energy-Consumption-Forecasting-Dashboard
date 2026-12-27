// Navigation bar shared by every page.
// When a page is built, set its "ready" value to true.
const PAGES = [
  { name: "History", file: "history.html", ready: true },
  { name: "Comparison", file: "compare.html", ready: false },
  { name: "What-if", file: "whatif.html", ready: false },
  { name: "Replay", file: "replay.html", ready: false },
  { name: "Alerts", file: "alerts.html", ready: false },
  { name: "Reports", file: "reports.html", ready: false },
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
