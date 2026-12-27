// Page behaviour that CSS and htmx can't cover.

const root = document.documentElement;
const find = (selector) => document.querySelector(selector);

function animate(change) {
  if (!document.startViewTransition) return change();
  // A second change skips the running animation, which is fine.
  document.startViewTransition(change).ready.catch(() => {});
}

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
  animate(() => { root.dataset[target.name] = target.value; });
});

// Calendar: the open day, and the day under the pointer, get more room.

const calendar = find("#calendar");
const openDay = () => find("[data-open]").dataset.open;

function giveRoomTo(square) {
  const position = (name) => (square ? Number(square.style.getPropertyValue(name)) : -1);
  const tracks = (count, large, size) =>
    Array.from({ length: count }, (_, i) => `minmax(0, ${i === large ? size : 1}fr)`).join(" ");
  calendar.style.setProperty("--columns", tracks(7, position("--column"), 1.55));
  calendar.style.setProperty("--rows", tracks(find(".wall")?.dataset.rows ?? 5, position("--row"), 1.45));
}

function showOpenDay() {
  find(".square.open")?.classList.remove("open");
  const square = document.getElementById(`square-${openDay()}`);
  square?.classList.add("open");
  giveRoomTo(square);
}

function moveBy(days) {
  const [year, month, day] = openDay().split("-").map(Number);
  const target = new Date(Date.UTC(year, month - 1, day + days)).toISOString().slice(0, 10);
  const square = document.getElementById(`square-${target}`);
  square ? square.click() : location.assign(`/day/${target}`);
}

function toggleFocus() {
  animate(() => {
    const focused = document.body.classList.toggle("focused");
    find("#focus").textContent = focused ? "Done" : "Focus";
    find("#text").focus();
  });
}

if (calendar) {
  showOpenDay();
  document.addEventListener("htmx:afterSettle", showOpenDay);

  calendar.addEventListener("pointerover", ({ target }) => {
    const square = target.closest(".square");
    if (square) giveRoomTo(square);
  });
  calendar.addEventListener("pointerleave", showOpenDay);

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
