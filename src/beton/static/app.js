// Page behaviour that CSS and htmx can't cover.

const find = (selector) => document.querySelector(selector);

// Saving. Counting what is typed tells whether the newest words are saved.

let typed = 0;
let saved = 0;

document.addEventListener("input", ({ target }) => {
  typed++;
  if (target.closest("#text, .note")) find("#saved").textContent = "";
});

document.addEventListener("htmx:beforeRequest", ({ detail }) => { detail.xhr.typed = typed; });

document.addEventListener("htmx:afterRequest", ({ detail, target }) => {
  if (!detail.successful) return;
  find("#save-error").hidden = true;
  if (detail.requestConfig.verb === "put") saved = detail.xhr.typed;
  if (target.matches("#text, .note") && saved === typed) find("#saved").textContent = "Saved";
});

for (const failure of ["htmx:sendError", "htmx:responseError"]) {
  document.addEventListener(failure, () => { find("#save-error").hidden = false; });
}

// A half-typed date keeps its old value, so it can't hold back the rest of a job.
function keepOldDates(form, values) {
  for (const { name, defaultValue } of form.querySelectorAll("input:invalid")) values.set(name, defaultValue);
  return values;
}

document.addEventListener("htmx:configRequest", ({ detail }) => {
  if (detail.elt.matches(".details")) keepOldDates(detail.elt, detail.formData);
});

// Closing the tab right after typing must not lose the last words. Without anything new
// it must not save either: another window may have a newer text by now.
addEventListener("pagehide", () => {
  const edited = document.activeElement?.closest("[hx-put]");
  if (!edited || saved === typed) return;
  const fields = edited.matches("form") ? keepOldDates(edited, new FormData(edited)) : { [edited.name]: edited.value };
  fetch(edited.getAttribute("hx-put"), { method: "PUT", body: new URLSearchParams(fields), keepalive: true });
});

// Going back must not show a page from before your last change.
addEventListener("pageshow", ({ persisted }) => { if (persisted) location.reload(); });

// Edit buttons: show a row's form, and put the row back with Escape

document.addEventListener("click", ({ target }) => {
  if (!target.matches(".edit")) return;
  const row = target.closest(".editable");
  row.classList.add("editing");
  row.querySelector(".change input").focus();
});

document.addEventListener("keydown", ({ key, target }) => {
  const row = key === "Escape" && target.closest(".editing");
  if (!row) return;
  row.querySelector(".change").reset();
  row.classList.remove("editing");
  row.querySelector(".edit").focus();
});

// Keep your place when part of a page is replaced: open lists stay open,
// and with the keyboard you never fall back to the top of the page.

let openLists = [];
let byKeyboard = false;

document.addEventListener("htmx:beforeRequest", () => {
  openLists = [...document.querySelectorAll("details[open]")].map(({ id }) => id);
  byKeyboard = document.activeElement.matches(":focus-visible");
});

document.addEventListener("htmx:afterSettle", () => {
  for (const id of openLists) document.getElementById(id)?.setAttribute("open", "");
  if (byKeyboard && document.activeElement === document.body) find(".add")?.focus();
});

// Settings: apply appearance changes straight away, while htmx saves them.

find("#appearance")?.addEventListener("change", ({ target }) => {
  document.documentElement.dataset[target.name] = target.type === "checkbox" ? target.checked : target.value;
});

// Menu: switch between light and dark

document.addEventListener("click", ({ target }) => {
  if (!target.closest("#theme")) return;
  const page = document.documentElement;
  const macIsDark = matchMedia("(prefers-color-scheme: dark)").matches;
  const isDark = page.dataset.theme === "system" ? macIsDark : page.dataset.theme === "dark";
  const theme = isDark ? "light" : "dark";
  page.dataset.theme = theme;
  const choice = find(`#appearance [value="${theme}"]`);
  if (choice) choice.checked = true;
  htmx.ajax("POST", "/settings/appearance", { swap: "none", values: { theme } });
});

// Menu on a phone: "More" opens all of it

function toggleMenu() {
  const isOpen = find("#menu").classList.toggle("open");
  find("#more").textContent = isOpen ? "Close" : "More";
  find("#more").ariaExpanded = isOpen;
}

document.addEventListener("click", ({ target }) => {
  if (target.id === "more" || target.closest(".open :is(a, #sleep)")) toggleMenu();
});
document.addEventListener("keydown", ({ key }) => { if (key === "Escape" && find("#menu.open")) toggleMenu(); });

// Evening review: "Next" also adds what is still in the text field.

document.addEventListener("click", (event) => {
  const link = event.target.closest(".review a");
  const add = find("#add");
  if (!link || !add?.value.trim()) return;
  event.preventDefault();
  document.addEventListener("htmx:afterRequest", ({ detail }) => {
    if (detail.successful) location.assign(link.href);
  }, { once: true });
  add.form.requestSubmit();
});

// Search: remember the words, so going back shows the same results. Forgotten with the tab.

const search = find(".search");
if (search) {
  search.value = sessionStorage.getItem("search") ?? "";
  search.addEventListener("input", () => sessionStorage.setItem("search", search.value));
  addEventListener("load", () => { if (search.value) htmx.trigger(search, "search"); });
}

// Jobs: drag an application to another stage

let dragged;

document.addEventListener("dragstart", ({ target }) => { dragged = target.closest?.(".job"); });

for (const name of ["dragover", "drop", "dragend"]) {
  document.addEventListener(name, (event) => {
    if (!dragged) return;
    const stage = event.target.closest?.("[data-stage]");
    find(".drop-here")?.classList.remove("drop-here");
    if (name === "dragover" && stage) {
      event.preventDefault();
      stage.classList.add("drop-here");
    }
    if (name === "drop" && stage) {
      event.preventDefault();
      htmx.ajax("POST", `/jobs/${dragged.dataset.job}/stage`, { target: "#board", swap: "outerHTML", values: { stage: stage.dataset.stage } });
    }
    if (name !== "dragover") dragged = undefined;
  });
}

// Calendar

const calendar = find("#calendar");
const openDay = () => find("[data-open]").dataset.open;

function markOpenDay() {
  for (const square of document.querySelectorAll(".square")) {
    const isOpen = square.dataset.day === openDay();
    square.classList.toggle("open", isOpen);
    square.ariaCurrent = isOpen ? "date" : null;
  }
}

function moveBy(days) {
  const [year, month, day] = openDay().split("-").map(Number);
  const target = new Date(Date.UTC(year, month - 1, day + days)).toISOString().slice(0, 10);
  const square = document.getElementById(`square-${target}`);
  if (!square) return location.assign(`/day/${target}`);
  find("[data-open]").dataset.open = target; // so a second quick key press counts from here
  square.click();
}

function toggleFocus() {
  const focused = document.body.classList.toggle("focused");
  find("#focus").textContent = focused ? "Done" : "Focus";
  const text = find("#text");
  text.focus();
  if (focused) text.setSelectionRange(text.value.length, text.value.length);
}

if (calendar) {
  markOpenDay();
  document.addEventListener("htmx:afterSettle", markOpenDay);

  // On a phone the day is below the calendar, so make sure you see it.
  document.addEventListener("htmx:afterSettle", ({ detail }) => {
    if (detail.target.id === "day") find("#day h1").scrollIntoView({ block: "nearest" });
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
