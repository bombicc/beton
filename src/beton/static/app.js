// Page behaviour that CSS and htmx can't cover.

const find = (selector) => document.querySelector(selector);

// Saving. Counting what is typed tells whether the newest words are saved.

const SAVES_ITSELF = "[hx-put]:not(.change, button)";
const SAYS_SAVED = "#text, .note, .details, .question";  // these have "Saved" on their page
let typed = 0;
let saved = 0;
const unsaved = new Set();  // what could not be saved yet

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
  if (target.matches(".details")) {
    for (const field of target.querySelectorAll("input:valid")) field.defaultValue = field.value;
  }
  if (target.matches(SAYS_SAVED) && saved === typed) find("#saved").textContent = "Saved";
});

for (const [failure, advice] of [
  ["htmx:sendError", "Not saved. Check that Beton is still running, then try again."],
  ["htmx:responseError", "Not saved. Reload the page and try again."],
]) {
  document.addEventListener(failure, ({ target, detail }) => {
    const isRefused = detail.xhr.status >= 400 && detail.xhr.status < 500;  // the same again won't help
    const isKept = target.matches(SAVES_ITSELF) && !isRefused;
    if (isKept) unsaved.add(target);
    find("#save-error").textContent = isKept ? "Not saved yet. Start Beton again, and keep this page open." : advice;
    find("#save-error").hidden = false;
  });
}

// Until Beton is back, try again by itself, and ask before the page closes.
setInterval(() => {
  const [field] = unsaved;
  if (field) htmx.trigger(field, "change");
}, 5_000);
addEventListener("beforeunload", (event) => { if (unsaved.size && !isOutdated) event.preventDefault(); });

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
  if (edited) unsaved.add(edited);
  for (const field of unsaved) {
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
  if (persisted && find("#menu.open")) toggleMenu();
});

// Other open tabs show the change too, or their old text could be saved over the new one.
// A tab with words that aren't saved yet stays as it is.

let reload;

document.addEventListener("htmx:afterRequest", ({ detail }) => {
  if (detail.successful && detail.requestConfig.verb !== "get") localStorage.setItem("changed", Date.now());
});
addEventListener("storage", ({ key }) => {
  if (key !== "changed") return;
  clearTimeout(reload);
  reload = setTimeout(() => {
    const field = document.activeElement;
    const isAdding = field.matches("input:not([type]), textarea") && !field.closest(SAVES_ITSELF) && field.value;
    if (typed === saved && !isAdding) location.reload();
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

function arrive(elements) {
  if (isCalm.matches) return;
  for (const element of elements) element.animate({ opacity: [.3, 1] }, { duration: 250, easing: "cubic-bezier(.2, .8, .2, 1)" });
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

document.addEventListener("htmx:beforeSwap", () => {
  known = new Set([...document.querySelectorAll(rows)].filter((row) => !row.matches(".editing")).map(({ id }) => id));
});
document.addEventListener("htmx:afterSwap", ({ detail }) => {
  if (!known) return;  // htmx tells it for every new element, once is enough
  const part = wholeParts[detail.target.id];
  arrive([...document.querySelectorAll(part ?? rows)].filter(({ id }) => part || !known.has(id)));
  known = undefined;
});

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
  const { target, elt, issueRequest } = event.detail;
  if (elt.matches("[type=range]") && Number(elt.value) < 100) return;  // the list stays, so Cancel still works
  const forms = [...target.querySelectorAll(".editing > .change:not([data-saved])")];
  const others = forms.filter((form) => !form.parentElement.contains(elt) && form.checkValidity());
  if (!others.length) return;
  event.preventDefault();
  for (const form of forms) form.dataset.saved = "";  // or two open ones would keep saving each other
  for (const form of others) await htmx.ajax("PUT", form.getAttribute("hx-put"), { source: form, swap: "none" });
  issueRequest();
});

// Keep your place when part of a page is replaced: open lists stay open,
// and with the keyboard you never fall back to the top of the page.

let openLists = [];
let byKeyboard = false;
let places = [];  // the row you are in, or the ones next to it if you remove it

document.addEventListener("htmx:beforeRequest", () => {
  openLists = [...document.querySelectorAll("details[open]")].map(({ id }) => id);
  const focused = document.activeElement;
  byKeyboard = focused.matches(":focus-visible") && !focused.closest("dialog");
  const row = focused.closest(".editable[id]");
  places = [row, row?.nextElementSibling, row?.previousElementSibling].map((each) => each?.id);
});

document.addEventListener("htmx:afterSwap", () => {
  for (const id of openLists) document.getElementById(id)?.setAttribute("open", "");
});

document.addEventListener("htmx:afterSettle", () => {
  if (!byKeyboard || document.activeElement !== document.body) return;
  const row = places.map((id) => id && document.getElementById(id)).find(Boolean);
  (row?.querySelector(".edit") ?? find("main .add:not(.change *)"))?.focus();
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
  if (["theme", "colour"].includes(target.name)) return changeColours(() => { page.dataset[target.name] = target.value; });
  if (target.closest("main") && target.name in page.dataset) {
    page.dataset[target.name] = target.type === "checkbox" ? target.checked : target.value;
  }
  if (target.name === "own_colour") {
    page.style.setProperty("--own", target.value);
    page.style.setProperty("--own-hand", `url(/settings/arrow/${target.value.slice(1)}.svg) 3 3, pointer`);
  }
});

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

// Menu on a phone: "More" opens all of it

function toggleMenu() {
  const isOpen = find("#menu").classList.toggle("open");
  find("#more").textContent = isOpen ? "Close" : "More";
  find("#more").ariaExpanded = isOpen;
  arrive(find("#menu").children);
}

document.addEventListener("click", ({ target }) => {
  if (target.id === "more" || target.closest(".open #sleep")) toggleMenu();
});
document.addEventListener("keydown", ({ key }) => { if (key === "Escape" && find("#menu.open")) toggleMenu(); });

// Quick add: something for today, a task or a note, from any page

const thisDay = () => new Date().toLocaleDateString("sv");

function openQuickAdd() {
  if (find("#menu.open")) toggleMenu();
  if (find("#menu").offsetHeight) find("#quick").showModal();
}

document.addEventListener("click", ({ target }) => {
  if (target.closest("#add-anything")) openQuickAdd();
  if (target.matches("#quick, #quick .quiet")) find("#quick").close();  // the first is the space around it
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

// "Finish" in the evening review and "Start my first day" also add what is still in a text field.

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
document.addEventListener("submit", (event) => {
  if (!event.target.matches(".begin") || !stillTyped().length) return;
  event.preventDefault();
  addTyped().finally(() => event.target.submit());
});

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
}

// A result opens at its exact place. Words inside a text field get selected, but typing doesn't replace them.

const plain = (text) => text.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase();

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

function selectFound() {
  const words = plain(sessionStorage.getItem("search") ?? "").split(/\s+/).filter(Boolean);
  for (const field of document.querySelectorAll("#text, .note textarea, .details :is(input:not([type]), textarea)")) {
    const places = placesOf(field.value);
    const text = [...field.value].map(plain).join("");
    const word = words.find((each) => text.includes(each));
    if (!word) continue;
    const start = places[text.indexOf(word)];
    const end = places[text.indexOf(word) + word.length];
    scrollToLetter(field, start);
    field.focus({ preventScroll: true });
    field.setSelectionRange(start, end);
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
  const place = find(":is(li, p, header):target");
  place?.closest("details")?.setAttribute("open", "");
  place?.scrollIntoView();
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
    if (name === "drop" && place) {
      event.preventDefault();
      const values = { ...place.dataset, ...find("[data-open]")?.dataset };
      htmx.ajax("POST", dragged.dataset.move, { target: "#board, #plan", swap: "outerHTML", values });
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
  const square = () => document.getElementById(`square-${target}`);
  const show = () => square()?.scrollIntoView({ block: "nearest" }); // a full week can be longer than the screen
  const isInYear = find(".year") && find("#calendar h2").textContent === target.slice(0, 4);
  if (!square() && !find(".week") && !isInYear) return location.assign(`/day/${target}`);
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
    if (detail.target.id === "day" && detail.requestConfig.elt !== detail.target) find("#day h1").scrollIntoView({ block: "nearest" });
  });

  // In a short window the calendar scrolls, so start at the open day.
  if (calendar.scrollHeight > calendar.clientHeight) calendar.querySelector(".open")?.scrollIntoView({ block: "nearest" });

  // "Week" and "Month" go to the open day, if the calendar shows it.
  document.addEventListener("htmx:configRequest", ({ detail }) => {
    const isInYear = find(".year") && find("#calendar h2").textContent === openDay().slice(0, 4);
    if (!find(".square.open") && !isInYear) return;
    if (detail.elt.id === "show-week") detail.path = `/calendar/week/${openDay()}`;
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
    if (!isNew || isInUse || unsaved.size) return false;
    location.assign("/");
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

// Photos: a click shows one large. The arrow keys, a swipe or a click on it go to the next.

const viewer = find("#viewer");

if (viewer) {
  const part = (selector) => viewer.querySelector(selector);
  let shown, touched;

  const near = (step) => {
    const photos = [...document.querySelectorAll("[data-photo]")];
    return photos[photos.indexOf(shown) + step];
  };

  function showPhoto(link) {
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
    if (viewer.open) arrive([image]);
    if (document.activeElement.disabled) viewer.focus();  // or the arrow keys stop at the first and last
    if (!viewer.open) {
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

  viewer.addEventListener("pointerdown", ({ clientX }) => { touched = clientX; });
  viewer.addEventListener("pointerup", ({ clientX, pointerType }) => {
    const moved = clientX - touched;
    if (pointerType === "touch" && Math.abs(moved) > 40) showPhoto(near(-Math.sign(moved)));
  });
  viewer.addEventListener("click", ({ target }) => {
    if (target.matches("img")) showPhoto(near(1));
    else if (target.dataset.step) showPhoto(near(+target.dataset.step));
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
  if (!detail || !clicked.matches("a, button:not([name]), summary")) return;  // the keyboard clicks with 0, a name is still to be sent
  const dialog = clicked.closest("dialog");
  clicked.blur();
  dialog?.focus();  // so it still hears the arrow keys
});
