// Page behaviour that CSS and htmx can't cover.

const find = (selector) => document.querySelector(selector);

// Saving. Counting what is typed tells whether the newest words are saved.

const SAVES_ITSELF = "[hx-put]:not(.change, button)";
const SAYS_SAVED = "#text, .note, .details, .question";  // these have "Saved" on their page
let typed = 0;
let saved = 0;
const unsaved = new Set();  // what to save again. Until that worked, it also has data-unsaved.

document.addEventListener("input", ({ target }) => {
  if (target.closest(SAVES_ITSELF)) typed++;
  if (target.closest(SAYS_SAVED)) find("#saved").textContent = "";
});

document.addEventListener("htmx:beforeRequest", ({ detail }) => {
  detail.xhr.typed = typed;
  for (const field of unsaved) {  // Beton may be back, so try again before anything else happens
    unsaved.delete(field);
    if (field !== detail.elt) htmx.trigger(field, "change");
  }
});

let isOutdated = false;

document.addEventListener("htmx:afterRequest", ({ detail, target }) => {
  if (!detail.successful) return;
  if (!unsaved.size) find("#save-error").hidden = true;
  if (target.matches(SAVES_ITSELF)) saved = detail.xhr.typed;
  target.removeAttribute("data-unsaved");
  if (target.matches(".details")) {
    for (const field of target.querySelectorAll("input:valid")) field.defaultValue = field.value;
  }
  const isComplete = !target.matches(".details:has(:invalid)");
  if (target.matches(SAYS_SAVED) && saved === typed && isComplete) find("#saved").textContent = "Saved";
});

for (const [failure, advice] of [
  ["htmx:sendError", "Check that Beton is still running, then try again."],
  ["htmx:responseError", "Reload the page and try again."],
]) {
  document.addEventListener(failure, ({ target, detail }) => {
    const isRefused = detail.xhr.status >= 400 && detail.xhr.status < 500;  // the same again won't help
    const isWriting = target.matches(SAVES_ITSELF);
    const isReading = detail.requestConfig.verb === "get" || target.matches(".search");
    if (isWriting && !isRefused) unsaved.add(target);
    target.toggleAttribute("data-unsaved", isWriting && !isRefused);
    find("#save-error").textContent = detail.xhr.status === 507 ? detail.xhr.responseText
      : isReading ? `Beton didn't answer. ${advice}`
      : !isWriting ? `Not saved. ${advice}`
      : isRefused ? "Not saved. Copy your words, then reload the page."
      : "Not saved yet. Start Beton again, and keep this page open.";
    find("#save-error").hidden = false;
  });
}

// Until Beton is back, try again by itself, and ask before the page closes.
setInterval(() => {
  const [field] = unsaved;
  if (field) htmx.trigger(field, "change");
}, 5_000);
addEventListener("beforeunload", (event) => {
  if ((find("[data-unsaved]") || isTooLongToSaveLate()) && !isOutdated) event.preventDefault();
});

// Browsers send at most 64 KB from a page that is closing.
function isTooLongToSaveLate() {
  const { value } = document.activeElement;
  return saved !== typed && value?.length > 15_000 && new Blob([value]).size > 60_000;
}

// Only spaces are not enough to add something.
document.addEventListener("input", ({ target }) => {
  if (target.matches(".add[required]:not([type])")) target.setCustomValidity(target.value && !target.value.trim() ? "Type a few words" : "");
});

// A note and a job carry their name above the page too.
document.addEventListener("input", ({ target }) => {
  if (!target.matches(".note [name=title], .details [name=company]")) return;
  const name = target.value.trim() || target.defaultValue.trim() || "Untitled";
  document.title = `${name} · Beton`;
  if (target.name === "company") find("h1").textContent = name;
});

// A half-typed date keeps its old value, so it can't hold back the rest of a job.
function keepOldDates(form, values) {
  for (const { name, defaultValue } of form.querySelectorAll("input:invalid")) values.set(name, defaultValue);
  return values;
}

document.addEventListener("htmx:configRequest", ({ detail }) => {
  if (detail.elt.matches(".details")) keepOldDates(detail.elt, detail.formData);
});

// Once a date is empty, browsers don't say so again when its last part goes.
document.addEventListener("keyup", ({ target }) => {
  const isCleared = target.matches(".details [type^=date]:valid") && target.defaultValue && !target.value;
  if (isCleared) htmx.trigger(target, "change");
});

// Closing the tab right after typing must not lose the last words. Without anything new
// it must not save either: another window may have a newer text by now.
addEventListener("pagehide", () => {
  if (isOutdated) return;
  const edited = saved !== typed && document.activeElement?.closest(SAVES_ITSELF);
  for (const field of new Set([...document.querySelectorAll("[data-unsaved]"), edited])) {
    if (!field) continue;
    sessionStorage.setItem("savedLate", "yes");
    const values = field.matches("form") ? keepOldDates(field, new FormData(field)) : new FormData();
    if (field.name) values.set(field.name, field.value);
    fetch(field.getAttribute("hx-put"), { method: "PUT", body: values, keepalive: true });
    localStorage.setItem("changed", Date.now());
  }
});

// The page that opens next may be faster than that save, so it looks again.
if (sessionStorage.getItem("savedLate")) {
  sessionStorage.removeItem("savedLate");
  setTimeout(() => { if (!typed) location.reload(); }, 300);
}

// Going back must not show a page from before your last change.
const opened = Date.now();
addEventListener("pageshow", ({ persisted }) => {
  if (persisted && Number(localStorage.getItem("changed")) > opened) location.reload();
  if (persisted && find("#menu.open")) toggleMenu(false);
});

// Other open tabs show the change too, or their old text could be saved over the new one.
// A tab where you are in the middle of something waits until you are done, but takes the new texts.

let reload;

function isBusy() {
  const isHalfTyped = (field) => field.value !== field.defaultValue && !field.closest(SAVES_ITSELF);
  return typed !== saved || find("[data-unsaved], .editing, dialog[open], .htmx-request") || [...document.querySelectorAll("main :is(.add, textarea)")].some(isHalfTyped);
}

function showChange() {
  if (isBusy()) return reload = setTimeout(showChange, 2_000);
  const { id, selectionStart: start, selectionEnd: end } = document.activeElement;
  if (id) sessionStorage.setItem("cursor", JSON.stringify({ id, start, end }));
  location.reload();
}

// Only where nothing is being typed or still waits to be saved, and only from the very same place:
// by now, this address may be another day, and the questions may have another order.
async function takeNewTexts() {
  const place = (form) => form.getAttribute("hx-put") + (form.querySelector("[name=question]")?.value ?? "");
  const fields = (form) => form.matches("textarea") ? [form] : [...form.querySelectorAll("input, textarea")];
  const words = (form) => fields(form).map(({ value }) => value).join("\n");
  const isInUse = (form) => form.matches("[data-unsaved], .htmx-request") || (typed !== saved && form.contains(document.activeElement));

  const forms = [...document.querySelectorAll(SAYS_SAVED)].filter((form) => !isInUse(form)).map((form) => [form, words(form)]);
  const answer = await fetch(location.pathname);
  const page = new DOMParser().parseFromString(await answer.text(), "text/html");
  for (const [form, before] of forms) {
    const now = [...page.querySelectorAll(SAYS_SAVED)].find((each) => place(each) === place(form));
    if (!now || isInUse(form) || words(form) !== before) continue;
    const values = fields(now).map(({ value }) => value);
    fields(form).forEach((field, n) => { if (field.value !== values[n]) field.defaultValue = field.value = values[n]; });
  }
}

const cursor = JSON.parse(sessionStorage.getItem("cursor"));
sessionStorage.removeItem("cursor");
if (cursor) {
  const field = document.getElementById(cursor.id);
  field?.focus();
  if (field?.matches("textarea")) field.setSelectionRange(cursor.start, cursor.end);
}

document.addEventListener("htmx:afterRequest", ({ detail }) => {
  const isDone = detail.xhr.status >= 200 && detail.xhr.status < 400;  // also when it leads to another page
  if (isDone && detail.requestConfig.verb !== "get") localStorage.setItem("changed", Date.now());
});
addEventListener("storage", ({ key }) => {
  if (key !== "changed") return;
  clearTimeout(reload);
  reload = setTimeout(() => {
    if (isBusy()) takeNewTexts().catch(() => {});  // without an answer, they stay
    showChange();
  }, 500);
});

// After an import, not even words that aren't saved yet may go over the new journal.
document.addEventListener("imported", () => localStorage.setItem("imported", Date.now()));
addEventListener("storage", ({ key }) => {
  if (key !== "imported") return;
  isOutdated = true;
  location.assign("/");
});
document.addEventListener("htmx:beforeRequest", (event) => { if (isOutdated) event.preventDefault(); });

// What you open or add arrives softly. You see it from the first moment, so nothing waits for it.

const isCalm = matchMedia("(prefers-reduced-motion: reduce)");
const isPhone = matchMedia("(max-width: 44em)");
const easing = "cubic-bezier(.2, .8, .2, 1)";

// On a phone, the next month or photo comes from the right (way 1) and the one before from the left (-1).
function arrive(elements, way = 0) {
  if (isCalm.matches) return;
  const from = way && isPhone.matches ? { translate: [`${way * 30}%`, "0"] } : {};
  for (const element of elements) element.animate({ opacity: [.3, 1], ...from }, { duration: 250, easing });
}

function onSwipe(element, go) {
  let start;
  element.addEventListener("pointerdown", (event) => { start = event; });
  element.addEventListener("pointerup", ({ clientX, clientY, pointerType }) => {
    const [x, y] = [clientX - start?.clientX, clientY - start?.clientY];
    const isZoomed = visualViewport.scale > 1.05;  // then a finger moves the page
    if (pointerType === "touch" && !isZoomed && Math.abs(x) > Math.max(40, Math.abs(y))) go(-Math.sign(x));
  });
}

// A large change, like Focus, moves the way a new page does.
function changePage(change) {
  if (isCalm.matches || !document.startViewTransition) return change();
  document.documentElement.style.setProperty("--way", 0);
  document.startViewTransition(change);
}

document.addEventListener("click", ({ target }) => {
  const list = target.closest("summary")?.parentElement;
  if (list) arrive([...list.children].slice(1));
});

const wholeParts = { calendar: "#calendar > :not(header)", day: "#day", "your-year": "#your-year > :not(header)" };
const rows = ":is(li, header, .job)[id]";
let known;
let scrolled;  // how far your year is, where it doesn't fit

document.addEventListener("htmx:beforeSwap", () => {
  scrolled = find(".picture")?.scrollLeft;
  known = new Set([...document.querySelectorAll(rows)].filter((row) => !row.matches(".editing")).map(({ id }) => id));
});
document.addEventListener("htmx:afterSwap", ({ detail }) => {
  if (!known) return;  // htmx tells it for every new element, once is enough
  const part = wholeParts[detail.target.id];
  if (detail.target.id === "your-year") find(".picture").scrollLeft = scrolled;
  const way = { next: 1, back: -1 }[detail.requestConfig.elt.id];
  arrive([...document.querySelectorAll(part ?? rows)].filter(({ id }) => part || !known.has(id)), way);
  known = undefined;
});

// Words that are still in the plan's field come along to the day you open.

let words = sessionStorage.getItem("words");
sessionStorage.removeItem("words");
if (words && find("#add")) find("#add").value = words;

document.addEventListener("htmx:beforeSwap", ({ detail }) => {
  words = detail.target.id === "day" && find("#add").value;
  // An answer that isn't shown must not take the field with it.
  if (detail.swapOverride === "none") detail.serverResponse = detail.serverResponse.replaceAll("hx-preserve", "");
});
document.addEventListener("htmx:afterSwap", ({ detail }) => { if (words && detail.target.id === "day") find("#add").value = words; });

function openPage(address) {
  sessionStorage.setItem("words", find("#add").value);
  location.assign(address);
}

// Edit buttons: show a row's form. Cancel and Escape put the row back.

function stopEditing(row) {
  if (!row) return;
  row.querySelector(".change").reset();
  row.classList.remove("editing");
  arrive(row.children);
  row.querySelector(".edit").focus();
}

document.addEventListener("click", ({ target }) => {
  if (target.matches(".cancel")) stopEditing(target.closest(".editing"));
  if (!target.matches(".edit")) return;
  const row = target.closest(".editable");
  row.classList.add("editing");
  arrive(row.querySelectorAll(".change > *"));
  const field = row.querySelector(".change input");
  field.focus();
  if (field.type === "text") field.setSelectionRange(field.value.length, field.value.length);
});

document.addEventListener("keydown", ({ key, target }) => {
  if (key === "Escape") stopEditing(target.closest(".editing"));
});

// A list that is replaced must not take a half-typed correction with it, so that is saved first.

document.addEventListener("input", ({ target }) => { target.closest("[data-saved]")?.removeAttribute("data-saved"); });
document.addEventListener("htmx:confirm", async (event) => {
  const { target, elt, verb, path, triggeringEvent, issueRequest } = event.detail;
  if (verb === "get" && target.querySelector("[data-unsaved]")) {  // opens as a new page, which asks first
    event.preventDefault();
    return location.assign(path);
  }
  if (verb === "delete" && triggeringEvent?.detail > 1) return event.preventDefault();  // a double click on Edit
  if (elt.matches("[type=range]") && Number(elt.value) < 100) return;  // the list stays, so Cancel still works
  const forms = [...target.querySelectorAll(".editing > .change:not([data-saved])")];
  const others = forms.filter((form) => !form.parentElement.contains(elt) && form.checkValidity());
  if (!others.length) return;
  event.preventDefault();
  for (const form of forms) form.dataset.saved = "";  // or two open ones would keep saving each other
  for (const form of others) {
    await htmx.ajax("PUT", form.getAttribute("hx-put"), { source: form, swap: "none" });
    await joining;
  }
  issueRequest();
});

// Keep your place when part of a page is replaced: open lists stay open,
// and with the keyboard you never fall back to the top of the page.

let openLists = [];
let byKeyboard = false;
let places = [];  // the row you are in, or the ones next to it if you remove it
let renamed;  // the place of a row that may get another id
let button;  // what you used in it
let moving;  // the row that goes up, and what you typed in it

document.addEventListener("htmx:beforeRequest", ({ detail }) => {
  openLists = [...document.querySelectorAll("details[open]")].map(({ id }) => id);
  const focused = document.activeElement;
  byKeyboard = focused.matches(":focus-visible") && !focused.closest("dialog");
  const row = focused.closest(".editable[id]");
  const all = [...document.querySelectorAll(".editable[id]")];
  places = row ? [0, 1, -1].map((step) => all[all.indexOf(row) + step]?.id) : [];
  renamed = detail.requestConfig.verb === "put" ? all.indexOf(row) : -1;
  button = focused.matches(".tick") ? ".tick" : ".edit";
  const isUp = detail.elt.id.startsWith("up-");
  if (isUp) moving = { id: detail.elt.id, row: detail.elt.closest(".editable").id, name: detail.elt.closest(".editable").querySelector(".change .add").value };
});

document.addEventListener("htmx:afterSwap", () => {
  for (const id of openLists) document.getElementById(id)?.setAttribute("open", "");
});

document.addEventListener("htmx:afterSettle", () => {
  if (moving) {  // stay in it, so a few clicks bring it to the top
    const row = document.getElementById(moving.row);
    row.classList.add("editing");
    row.querySelector(".change .add").value = moving.name;
    if (byKeyboard) (document.getElementById(moving.id) ?? row.querySelector(".cancel")).focus();
    moving = undefined;
    return;
  }
  if (!byKeyboard || document.activeElement !== document.body) return;
  const [same, ...others] = places.map((id) => id && document.getElementById(id));
  const row = [same, document.querySelectorAll(".editable[id]")[renamed], ...others].find((each) => each?.checkVisibility());
  (row?.querySelector(button) ?? find("main .add:not(.change *)"))?.focus();
});

// New colours are there all at once, or some parts would fade behind the rest.
function changeColours(change) {
  const { style } = document.documentElement;
  style.setProperty("--quick", "0s");
  change();
  requestAnimationFrame(() => requestAnimationFrame(() => style.removeProperty("--quick")));
}

// Settings: apply appearance changes straight away, while htmx saves them.

document.addEventListener("input", ({ target }) => {
  const page = document.documentElement;
  if (["theme", "colour"].includes(target.name)) {
    changeColours(() => { page.dataset[target.name] = target.value; });
    return placeColour();
  }
  if (target.closest("main") && target.name in page.dataset) {
    page.dataset[target.name] = target.type === "checkbox" ? target.checked : target.value;
  }
});

// Your own colour: a strip with all the colours that words can be read on. Everything follows while you slide.

const strip = find("#any-colour");
let colours = [];  // one for each degree of the colour wheel

// The red, green and blue of some colours, as the screen shows them
function inPixels(many) {
  const canvas = Object.assign(document.createElement("canvas"), { width: many.length, height: 1 });
  const context = canvas.getContext("2d");
  many.forEach((colour, n) => { context.fillStyle = colour; context.fillRect(n, 0, 1, 1); });
  const { data } = context.getImageData(0, 0, many.length, 1);
  return many.map((_, n) => [...data.subarray(4 * n, 4 * n + 3)]);
}

// The strip stands at the colour you have
function placeColour() {
  if (!strip) return;
  const [now] = inPixels([getComputedStyle(strip).color]);
  const distances = colours.map((colour) => Math.hypot(...colour.map((part, n) => part - now[n])));
  strip.value = distances.indexOf(Math.min(...distances));
}

if (strip) {
  const inHex = (colour) => `#${colour.map((part) => part.toString(16).padStart(2, "0")).join("")}`;
  const [own, saved] = [find('[name="colour"][value="own"]'), find('[name="own_colour"]')];
  const { dataset, style } = document.documentElement;
  colours = inPixels(Array.from({ length: 360 }, (_, angle) => `oklch(.5 .2 ${angle})`));
  strip.style.background = `linear-gradient(to right, ${colours.filter((_, angle) => angle % 10 === 0).map(inHex)})`;
  placeColour();
  strip.addEventListener("input", () => {
    saved.value = inHex(colours[strip.value]);
    own.checked = true;
    changeColours(() => {
      dataset.colour = "own";
      style.setProperty("--own", saved.value);
    });
  });
  strip.addEventListener("change", () => style.setProperty("--own-hand", `url(/settings/arrow/${saved.value.slice(1)}.svg) 3 3, pointer`));
}

// Settings: Up moves a row, and htmx saves the new order.

document.addEventListener("click", ({ target }) => {
  if (!target.matches(".up")) return;
  const row = target.closest(".option");
  row.previousElementSibling.before(row);
  const isFirst = !row.previousElementSibling;  // there it has no button
  (isFirst ? row.nextElementSibling.querySelector(".up") : target).focus();
  htmx.trigger(row, "moved");
});

// Menu: switch between light and dark

document.addEventListener("click", ({ target }) => {
  if (!target.closest("#theme")) return;
  const page = document.documentElement;
  const systemIsDark = matchMedia("(prefers-color-scheme: dark)").matches;
  const isDark = page.dataset.theme === "system" ? systemIsDark : page.dataset.theme === "dark";
  const theme = isDark ? "light" : "dark";
  changeColours(() => { page.dataset.theme = theme; });
  const choice = find(`main [name="theme"][value="${theme}"]`);
  if (choice) choice.checked = true;
  htmx.ajax("POST", "/settings/choices", { swap: "none", values: { theme } });
});

// Menu on a phone: "More" opens all of it. It grows out of the bar and goes back into it.

async function toggleMenu(isMoving = isPhone.matches && !isCalm.matches) {
  const [menu, more] = [find("#menu"), find("#more")];
  const shapes = ["inset(calc(100% - var(--bar)) 0 0)", "inset(0)"];
  const move = (from, to) => menu.animate({ clipPath: [from, to] }, { duration: 250, easing }).finished;
  const isOpen = more.ariaExpanded !== "true";
  more.textContent = isOpen ? "Close" : "More";
  more.ariaExpanded = isOpen;
  if (isMoving && !isOpen) await move(...shapes.toReversed());
  menu.classList.toggle("open", more.ariaExpanded === "true");  // a quick tap can open it again on its way down
  if (isMoving && isOpen) move(...shapes);
  else if (!isMoving) arrive(menu.children);
}

document.addEventListener("click", ({ target }) => {
  if (target.id === "more" || target.closest(".open #sleep")) toggleMenu();
});
document.addEventListener("keydown", ({ key }) => { if (key === "Escape" && find("#menu.open")) toggleMenu(); });

// Quick add: something for today, a task or a note, from any page

const thisDay = () => new Date().toLocaleDateString("sv");

function openQuickAdd() {
  if (find("#menu.open")) toggleMenu();
  if (find("#menu").offsetHeight && !find("#menu").inert) find("#quick").showModal();
}

let pressed;  // selecting words may end outside of the window, which is no click there

document.addEventListener("pointerdown", ({ target }) => { pressed = target; });
document.addEventListener("click", ({ target }) => {
  if (target.closest("#add-anything")) openQuickAdd();
  const isAround = target.id === "quick" && pressed === target;
  if (isAround || target.matches("#quick .quiet")) find("#quick").close();
});

document.addEventListener("keydown", (event) => {
  const { key, target } = event;
  if (key.toLowerCase() !== "n" || event.metaKey || event.ctrlKey || event.altKey) return;
  if (target.matches("input, textarea, select") || find("dialog[open]")) return;
  event.preventDefault();
  openQuickAdd();
});

document.addEventListener("submit", (event) => {
  const { target: form, submitter } = event;
  if (form.id !== "quick-form") return;
  event.preventDefault();
  const title = form.elements.title.value;
  const [address, list, values, added] = {
    plan: [`/day/${thisDay()}/plan`, "#plan", { text: title, ...find("[data-open]")?.dataset }, "Added to today"],
    task: ["/tasks", "#tasks", { quick: !find("#tasks") }, "Added to your tasks"],
    note: ["/notes", null, { quick: true }, "Added to your notes"],
  }[submitter.value];
  form.dataset.added = added;
  const target = list && find(list);  // on the page it belongs to, it appears straight away
  htmx.ajax("POST", address, { source: form, target: target ?? form, swap: target ? "outerHTML" : "none", values })
    .catch(() => {});  // the page already says that it was not saved
});

document.addEventListener("htmx:afterRequest", ({ detail, target }) => {
  if (target.id !== "quick-form" || !detail.successful) return;
  target.reset();
  find("#quick").close();
  if (detail.xhr.status === 204 && detail.pathInfo.requestPath === location.pathname) return location.reload();  // Notes
  if (!detail.xhr.getResponseHeader("HX-Trigger")) tell(target.dataset.added);  // or Beton says where it went
  const isTask = detail.pathInfo.requestPath === "/tasks";
  if (isTask && find("#plan")) htmx.ajax("GET", `/day/${openDay()}/plan`, { target: "#plan", swap: "outerHTML" });  // it may be due
});

let told;

function tell(text) {
  find("#added").textContent = text;
  clearTimeout(told);
  told = setTimeout(() => { find("#added").textContent = ""; }, 3000);
}

document.addEventListener("tell", ({ detail }) => tell(detail.value));  // Beton answered with something to say
let joining;
document.addEventListener("ask", ({ target: form, detail }) => {  // or with a question
  if (!confirm(detail.value)) return;
  const more = "saved" in form.dataset ? { swap: "none" } : {};  // the list is about to be replaced anyway
  const join = () => htmx.ajax("PUT", form.getAttribute("hx-put"), { source: form, values: { join: true }, ...more });
  joining = Promise.resolve().then(join);  // once the form's first request is over, or htmx doesn't wait for this one
});

// "Finish" in the evening review also adds what is still in a text field.

const stillTyped = () => [...document.querySelectorAll("#add, .new-entry .add")].filter(({ value }) => value.trim());

async function addTyped() {
  for (const { form } of stillTyped()) {
    await htmx.ajax("POST", form.getAttribute("hx-post"), { source: form, swap: "none" });
  }
}

document.addEventListener("click", (event) => {
  const link = event.target.closest(".review a, #panel a");
  if (!link || !stillTyped().length) return;
  event.preventDefault();
  addTyped().then(() => location.assign(link.href), () => {});  // the page already says what was not saved
});

// An empty date looks empty.
function markEmptyDates() {
  for (const field of document.querySelectorAll("[type^=date]")) field.classList.toggle("no-date", !field.value && !field.validity.badInput);
}
markEmptyDates();
for (const name of ["input", "htmx:afterSettle"]) document.addEventListener(name, markEmptyDates);
document.addEventListener("reset", () => setTimeout(markEmptyDates));

// Scrolling with the mouse over a number must not change it.
document.addEventListener("wheel", ({ target }) => {
  if (target.type === "number" && target === document.activeElement) target.blur();
}, { passive: true });

// Search: remember the words, so going back shows the same results. Forgotten with the tab.

const search = find(".search");
if (search) {
  search.value = sessionStorage.getItem("search") ?? "";
  search.addEventListener("input", () => sessionStorage.setItem("search", search.value));
  addEventListener("load", () => { if (search.value) htmx.trigger(search, "search"); });

  // Going back also returns to the result you came from.
  const [visit] = performance.getEntriesByType("navigation");
  const top = visit?.type === "back_forward" && Number(sessionStorage.getItem("searchTop"));
  if (top) document.addEventListener("htmx:afterSettle", () => scrollTo({ top, behavior: "instant" }), { once: true });
  addEventListener("pagehide", () => sessionStorage.setItem("searchTop", scrollY));

  // A new tab doesn't know the words, so they are left for it once.
  for (const name of ["click", "auxclick"]) {
    document.addEventListener(name, ({ target, metaKey, ctrlKey, shiftKey, button }) => {
      const isNewTab = button === 1 || metaKey || ctrlKey || shiftKey;
      if (target.closest("#results a") && isNewTab) localStorage.setItem("searchInNewTab", search.value);
    });
  }
}

const searched = () => plain(sessionStorage.getItem("search") ?? "").split(/\s+/).filter(Boolean);

if (location.hash && localStorage.getItem("searchInNewTab")) {
  sessionStorage.setItem("search", localStorage.getItem("searchInNewTab"));
  localStorage.removeItem("searchInNewTab");
}

// A result opens at its exact place. Words inside a text field get selected, but typing doesn't replace them.

const ALIKE = { "‘": "'", "’": "'", "“": '"', "”": '"', "„": '"', ł: "l", ø: "o", đ: "d" };  // as in database.py
const plain = (text) => text.toLowerCase().normalize("NFD").replace(/\p{M}/gu, "").replace(/[‘’“”„łøđ]/g, (letter) => ALIKE[letter]);

// Some letters, like the heart in an emoji or an accent, are longer or shorter once they are plain.
function placesOf(text) {
  const places = [];
  let place = 0;
  for (const letter of text) {
    for (const _ of plain(letter)) places.push(place);
    place += letter.length;
  }
  return [...places, place];
}

// Where most of the words are close to each other, or else the first of them. The same as in search.py.
function findTogether(value, words = searched()) {
  const text = [...value].map(plain).join("");
  const found = [];
  for (const word of new Set(words)) {
    for (let at = text.indexOf(word), n = 0; at >= 0 && n < 200; at = text.indexOf(word, at + word.length), n++) found.push({ at, word });
  }
  if (!found.length) return;
  const near = ({ at }) => new Set(found.filter((each) => each.at >= at && each.at < at + 60).map(({ word }) => word)).size;
  const [best] = found.map((each) => ({ ...each, near: near(each) })).sort((a, b) => b.near - a.near || a.at - b.at);
  const places = placesOf(value);
  return [places[best.at], places[best.at + best.word.length]];
}

function selectFound() {
  const name = plain([...document.querySelectorAll(".details :is([name=company], [name=role])")].map(({ value }) => value).join(" "));
  const others = searched().filter((word) => !name.includes(word));  // the results show where these are
  for (const field of document.querySelectorAll("#text, .note textarea, .details :is(input:not([type]), textarea)")) {
    const found = findTogether(field.value, others.length ? others : searched());
    if (!found) continue;
    const [start, end] = found;
    if (field.matches("textarea")) scrollToLetter(field, start);
    field.focus({ preventScroll: true });
    field.setSelectionRange(start, end);
    if (field.matches("input")) {  // a long one shows its beginning
      field.scrollIntoView({ block: "center" });
      field.scrollLeft = field.scrollWidth * start / field.value.length - field.clientWidth / 2;
    }
    for (const typing of ["keypress", "beforeinput"]) {  // Safari needs the first, phones the second
      field.addEventListener(typing, () => {
        if (field.selectionStart === start && field.selectionEnd === end) field.setSelectionRange(end, end);
      }, { once: true });
    }
    return;
  }
}

// Browsers can't scroll to a letter in a field. Its height with only the text before it says where it is.
function scrollToLetter(field, position) {
  const text = field.value;
  field.value = text.slice(0, position);
  const height = field.scrollHeight;
  field.value = text;
  field.style.scrollMarginTop = `${innerHeight / 2 - height}px`;
  field.scrollIntoView();
}

if (location.hash) {
  if (location.hash === "#found") document.fonts.ready.then(selectFound);  // another font wraps differently
  const id = location.hash.slice(1);
  const place = document.getElementById(id) ?? document.getElementById(decodeURIComponent(id));
  place?.closest("details")?.setAttribute("open", "");
  place?.scrollIntoView();
  if (place?.closest(".change")) place.closest(".editable").querySelector(".edit").click();
  if (place?.matches(".answers p")) addEventListener("load", () => setTimeout(() => markFound(place)));  // the browser scrolls first
}

// An answer can be longer than the screen.
function markFound({ firstChild: text }) {
  const found = findTogether(text.data);
  if (!found) return;
  const range = document.createRange();
  range.setStart(text, found[0]);
  range.setEnd(text, found[1]);
  getSelection().removeAllRanges();
  getSelection().addRange(range);
  const scroller = find("#day");
  const by = range.getBoundingClientRect().top - innerHeight / 2;
  scroller.scrollBy(0, by);
  scrollBy(0, range.getBoundingClientRect().top - innerHeight / 2);  // on a phone, the page scrolls
}

// Clicking the chosen score again clears it. defaultChecked remembers what was chosen before the click.

document.addEventListener("click", ({ target: score }) => {
  if (!score.matches(".ratings [type=radio]")) return;
  if (!score.matches(":focus-visible")) score.blur();  // after a mouse click, the arrow keys go to other days again
  const clear = score.defaultChecked;
  for (const each of score.form.elements[score.name]) each.defaultChecked = each === score && !clear;
  if (!clear) return;
  score.checked = false;
  score.dispatchEvent(new Event("change", { bubbles: true }));
});
document.addEventListener("keydown", ({ key, target }) => {
  if (!["Backspace", "Delete"].includes(key) || !target.matches(".ratings [type=radio]:checked")) return;
  target.checked = target.defaultChecked = false;
  target.dispatchEvent(new Event("change", { bubbles: true }));
});

// Scrolling with a finger that starts on a progress bar must not change it.
let progress;
document.addEventListener("pointerdown", ({ target }) => { if (target.type === "range") progress = target.value; }, { capture: true });
document.addEventListener("pointercancel", ({ target }) => {
  if (target.type !== "range") return;
  target.value = progress;
  target.oninput();
});

// Drag a job to another stage, or a plan item to another day of the week

let dragged;

document.addEventListener("dragstart", ({ target }) => { dragged = target.closest?.("[data-move]"); });

for (const name of ["dragover", "drop", "dragend"]) {
  document.addEventListener(name, (event) => {
    if (!dragged) return;
    const place = event.target.closest?.("[data-stage], .week > li");
    find(".drop-here")?.classList.remove("drop-here");
    if (name === "dragover" && place) {
      event.preventDefault();
      place.classList.add("drop-here");
    }
    if (name === "drop") event.preventDefault();  // or a text field would take its address
    if (name === "drop" && place) {
      const values = { ...place.dataset, ...find("[data-open]")?.dataset };
      htmx.ajax("POST", dragged.dataset.move, { target: "#board, #plan", swap: "outerHTML", values });
    }
    if (name !== "dragover") dragged = undefined;
  });
}

// Photos and files: drop them on the open day, or paste them into the journal.

let isFromHere = false;  // a photo of this page is not a new one
let dropping;

document.addEventListener("dragstart", () => { isFromHere = true; });
document.addEventListener("dragend", () => { isFromHere = false; });

function addFiles(files) {
  const field = find("#day .attach input");
  if (field.disabled) return tell("Still adding the ones before");
  field.files = files;
  field.dispatchEvent(new Event("change", { bubbles: true }));
}

for (const name of ["dragover", "drop"]) {
  document.addEventListener(name, (event) => {
    if (isFromHere || !event.dataTransfer?.types.includes("Files") || event.target.type === "file") return;
    event.preventDefault();  // or the browser leaves Beton to show the file
    const journal = event.target.closest?.("#day") && find(".journal");
    clearTimeout(dropping);
    journal?.classList.toggle("drop-here", name === "dragover");
    dropping = setTimeout(() => find(".journal.drop-here")?.classList.remove("drop-here"), 600);
    if (name === "drop" && journal) addFiles(event.dataTransfer.files);
  });
}

document.addEventListener("paste", (event) => {
  const { files, types } = event.clipboardData;
  if (event.target.closest?.(".journal") && files.length && !types.includes("text/plain")) {
    event.preventDefault();
    addFiles(files);
  }
});

// On your first day, the plan also knows what the fields say next. They stay when it is replaced.
document.addEventListener("htmx:afterSettle", () => {
  if (!find("#plan") || !find("#text")) return;
  find("#add").placeholder = find("#plan").dataset.add;
  find("#text").placeholder = find("#plan").dataset.write;
});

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
  const square = () => document.getElementById(`square-${target}`);
  const show = () => square()?.scrollIntoView({ block: "nearest" }); // a full week can be longer than the screen
  const isInYear = find(".year") && find("#calendar h2").textContent === target.slice(0, 4);
  if (!square() && !find(".week") && !isInYear) return openPage(`/day/${target}`);
  find("[data-open]").dataset.open = target; // so a second quick key press counts from here
  if (isInYear) return loadDay(target);
  if (square()) {
    show();
    return square().click();
  }

  // The day is in another week: bring in both.
  const hadFocus = document.activeElement.matches(".square");
  htmx.ajax("GET", `/calendar/week/${target}`, "#calendar").then(() => {
    show();
    if (hadFocus) square()?.focus();
  });
  loadDay(target);
}

function loadDay(day) {
  htmx.trigger("#day", "htmx:abort");  // drop a day that is still on its way
  htmx.ajax("GET", `/day/${day}`, { source: "#day", push: "true" });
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

  // Another week opens the same weekday, so you never write on a day you don't see.
  document.addEventListener("htmx:afterSettle", ({ detail }) => {
    if (detail.target !== calendar || !find(".week") || find(".square.open")) return;
    const weekday = (new Date(openDay()).getUTCDay() + 6) % 7;
    loadDay(document.querySelectorAll(".week .square")[weekday].dataset.day);
  });

  // On a phone the day is below the calendar, so make sure you see the one you picked.
  document.addEventListener("htmx:afterSettle", ({ detail }) => {
    if (detail.target.id === "day" && detail.requestConfig.elt !== detail.target) find("#day h1").scrollIntoView({ block: "nearest", behavior: isCalm.matches ? "auto" : "smooth" });
  });

  onSwipe(calendar, (way) => find(way > 0 ? "#next" : "#back").click());

  // In a short window the calendar scrolls, so start at the open day.
  if (calendar.scrollHeight > calendar.clientHeight) calendar.querySelector(".open")?.scrollIntoView({ block: "nearest" });

  // "Week", "Month" and "Year" go to the open day, if the calendar shows it.
  document.addEventListener("htmx:configRequest", ({ detail }) => {
    const isInYear = find(".year") && find("#calendar h2").textContent === openDay().slice(0, 4);
    if (!find(".square.open") && !isInYear) return;
    if (detail.elt.id === "show-week") detail.path = `/calendar/week/${openDay()}`;
    if (detail.elt.id === "show-year") detail.path = `/calendar/${openDay().slice(0, 4)}`;
    if (detail.elt.id === "show-month") detail.path = `/calendar/${openDay().slice(0, 7).replace("-", "/")}`;
  });

  // In a week, the plan next to a day opens it too.
  document.addEventListener("click", ({ target }) => {
    if (!target.closest(".square")) target.closest(".week > li")?.querySelector(".square").click();
  });

  document.addEventListener("click", ({ target }) => { if (target.id === "focus") changePage(toggleFocus); });

  document.addEventListener("keydown", (event) => {
    if (find("dialog[open]")) return;  // a photo lies over the day
    if (document.body.classList.contains("focused")) return event.key === "Escape" && changePage(toggleFocus);
    const row = find(".week") ? 1 : 7;
    const days = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -row, ArrowDown: row }[event.key];
    const isTyping = event.target.matches("input, select, textarea") && !event.target.matches("#add:placeholder-shown");
    if (!days || event.metaKey || event.altKey || isTyping) return;
    event.preventDefault();
    moveBy(days);
  });

  // A new day opens by itself once you have stopped, or with the first key in the morning.
  let lastUsed = Date.now();

  function openNewDay() {
    const isNew = thisDay() !== calendar.dataset.today;
    const isInUse = Date.now() - lastUsed < 10 * 60_000;
    if (!isNew || isInUse || find("[data-unsaved]")) return false;
    openPage(openDay() === calendar.dataset.today ? "/" : `/day/${openDay()}`);  // another day stays open
    return true;
  }

  setInterval(openNewDay, 30_000);
  for (const name of ["keydown", "pointerdown"]) {
    addEventListener(name, (event) => {
      if (openNewDay()) event.preventDefault();  // the key was meant for the new day
      lastUsed = Date.now();
    }, { capture: true });
  }
}

// The evening review waits for your first answer. On a phone, the keyboard would cover the page.
const firstAnswer = [...document.querySelectorAll(".question textarea")].find(({ value }) => !value);
if (matchMedia("(hover: hover)").matches) firstAnswer?.focus({ preventScroll: true });

// Photos: a click shows one large. The arrow keys, a swipe or a click on it go to the next.

const viewer = find("#viewer");

if (viewer) {
  const part = (selector) => viewer.querySelector(selector);
  let shown, openedAt;

  const near = (step) => {
    const photos = [...document.querySelectorAll("[data-photo]")];
    return photos[photos.indexOf(shown) + step];
  };

  function showPhoto(link, way) {
    if (!link) return;
    shown = link;
    const photos = [...document.querySelectorAll("[data-photo]")];
    const small = link.querySelector("img");
    viewer.style.setProperty("--shape", link.closest("li").style.getPropertyValue("--shape"));

    // The small one is here already. The large one takes its place once it is ready.
    const [image, large] = [new Image(), new Image()];
    [image.src, image.alt, image.decoding] = [small.src, small.alt, "sync"];
    large.src = part(".original").href = link.href;
    large.decode().then(() => { image.src = large.src; }, () => {});
    part("div").replaceChildren(image);
    part("div").scrollTop = 0;

    part("strong").textContent = link.dataset.photo;
    part("span").textContent = `${photos.indexOf(link) + 1} of ${photos.length}`;
    part(".day").href = link.dataset.day;
    part(".day").hidden = !!link.closest("#files");  // it is open already
    part(".remove").hidden = !link.closest("#files");
    for (const button of viewer.querySelectorAll("[data-step]")) {
      const next = near(+button.dataset.step);
      button.disabled = !next;
      if (next) next.querySelector("img").loading = "eager";
    }
    if (viewer.open) arrive([image], way);
    if (document.activeElement.disabled) viewer.focus();  // or the arrow keys stop at the first and last
    if (!viewer.open) {
      openedAt = Date.now();
      viewer.showModal();
      viewer.focus();  // or the first button gets a ring
    }
  }

  document.addEventListener("click", (event) => {
    const link = event.target.closest("[data-photo]");
    if (!link || event.metaKey || event.ctrlKey || event.shiftKey) return;
    event.preventDefault();
    if (event.detail) link.blur();  // so closing the photo doesn't come back to it
    showPhoto(link);
  });

  onSwipe(viewer, (way) => showPhoto(near(way), way));
  viewer.addEventListener("click", ({ target, detail }) => {
    if (detail > 1 && Date.now() - openedAt < 500) return;  // the second half of a double click
    if (target.matches("img")) showPhoto(near(1), 1);
    else if (target.dataset.step) showPhoto(near(+target.dataset.step), +target.dataset.step);
    else if (target.matches("#viewer, #viewer div, .close, .remove")) viewer.close();  // the first two are the space around it
    if (target.matches(".remove")) shown.closest("li").querySelector("button").click();
  });
  viewer.addEventListener("keydown", (event) => {
    const step = { ArrowLeft: -1, ArrowRight: 1 }[event.key];
    if (!step) return;
    event.stopPropagation();  // the day behind it stays open
    viewer.focus();
    showPhoto(near(step));
  });
}

// After a mouse click, the next key must not draw a ring around what you clicked. This runs after all other clicks.

document.addEventListener("click", ({ detail }) => {
  const clicked = document.activeElement;
  const isKeyboard = !detail || clicked.matches(":focus-visible");  // it clicks with 0, but not in Firefox
  if (isKeyboard || !clicked.matches("a, button:not([name]), summary")) return;  // a name is still to be sent
  const dialog = clicked.closest("dialog");
  clicked.blur();
  dialog?.focus();  // so it still hears the arrow keys
});
