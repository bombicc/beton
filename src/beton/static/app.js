// Page behaviour that CSS and htmx can't cover.

const find = (selector) => document.querySelector(selector);

// Saving

document.addEventListener("htmx:afterRequest", ({ detail, target }) => {
  find("#save-error").hidden = detail.successful;
  if (target.id === "text" && detail.successful) find("#saved").textContent = "Saved";
});

document.addEventListener("input", ({ target }) => {
  if (target.id === "text") find("#saved").textContent = "";
});

// Closing the tab right after typing must not lose the last words.
addEventListener("pagehide", () => {
  const text = find("#text");
  if (!text || document.activeElement !== text) return;
  fetch(text.getAttribute("hx-put"), { method: "PUT", body: new URLSearchParams({ text: text.value }), keepalive: true });
});

// Settings: apply appearance changes straight away, while htmx saves them.

find("#appearance")?.addEventListener("change", ({ target }) => {
  document.documentElement.dataset[target.name] = target.value;
});

// Calendar

const calendar = find("#calendar");
const openDay = () => find("[data-open]").dataset.open;

function markOpenDay() {
  find(".square.open")?.classList.remove("open");
  document.getElementById(`square-${openDay()}`)?.classList.add("open");
}

function moveBy(days) {
  const [year, month, day] = openDay().split("-").map(Number);
  const target = new Date(Date.UTC(year, month - 1, day + days)).toISOString().slice(0, 10);
  const square = document.getElementById(`square-${target}`);
  square ? square.click() : location.assign(`/day/${target}`);
}

function toggleFocus() {
  const focused = document.body.classList.toggle("focused");
  find("#focus").textContent = focused ? "Done" : "Focus";
  find("#text").focus();
}

if (calendar) {
  markOpenDay();
  document.addEventListener("htmx:afterSettle", markOpenDay);

  document.addEventListener("htmx:beforeRequest", ({ detail }) => {
    if (detail.target.id !== "day") return;
    const sweep = find("#sweep");
    sweep.getAnimations().forEach((animation) => animation.cancel());
    sweep.classList.remove("moving");
    requestAnimationFrame(() => sweep.classList.add("moving"));
  });

  document.addEventListener("click", ({ target }) => { if (target.id === "focus") toggleFocus(); });

  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && document.body.classList.contains("focused")) return toggleFocus();
    const days = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -7, ArrowDown: 7 }[event.key];
    if (!days || event.metaKey || event.altKey || event.target.matches("input, textarea")) return;
    event.preventDefault();
    moveBy(days);
  });

  // Start a new page at midnight, unless you are still writing.
  setInterval(() => {
    const changed = new Date().toLocaleDateString("sv") !== calendar.dataset.today;
    if (changed && !document.activeElement.matches("input, textarea")) location.assign("/");
  }, 30_000);
}
