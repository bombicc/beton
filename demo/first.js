// Loads the real Beton next to the first screen, and slides over to it.

import { calm, find, lastCells, squareAt, theme } from "./wall.js";

const PROJECT = "https://github.com/bombicc/beton";
const isPhone = matchMedia("(max-width: 44em)");  // as in Beton, which shows one week there
let ready = false;
let wanted = false;
let failed = false;
let canTryAgain = false;

// ---- The way into the demo and back ----

const go = find("#go");
go.onclick = () => {
  if (canTryAgain) return location.reload();
  if (failed) return location.assign(`${PROJECT}#readme`);
  if (ready) return enter();
  wanted = true;
  go.textContent = "Opening in a moment";
};
onpopstate = ({ state }) => show(Boolean(state?.demo));

function enter() {
  wanted = false;
  if (!history.state?.demo) history.pushState({ demo: true }, "");  // so that the browser's Back button leads back here
  show(true);
}

function show(demo) {
  const isOpen = document.body.classList.contains("open");
  if (demo === isOpen || (demo && !ready)) return;
  find("#demo").inert = !demo;
  find("#first").inert = demo;
  if (demo && !calm) carryMonth();
  document.body.classList.toggle("open", demo);
  if (!demo) return go.focus({ preventScroll: true });
  const arrived = () => find("iframe").focus({ preventScroll: true });  // earlier, the slide would jump
  if (calm) arrived();
  else find("#demo").addEventListener("transitionend", arrived, { once: true });
}

// A month of squares, or a week on a phone, travels along and becomes the demo's calendar. Without a calendar, the demo just slides.
function carryMonth() {
  const frame = find("iframe");
  const targets = [...frame.contentDocument.querySelectorAll(isPhone.matches ? ".square" : ".wall .square")];
  if (!targets.length) return;
  const scale = frame.getBoundingClientRect().width / frame.offsetWidth;
  const spots = targets.map((target) => {
    const { x, y, width, height } = target.getBoundingClientRect();
    return new DOMRect(x * scale, y * scale + frameSpace.offsetTop, width * scale, height * scale);
  });
  const left = Math.min(...spots.map(({ x }) => x));
  const top = Math.min(...spots.map(({ y }) => y));
  const [{ width, height }] = spots;
  const weeks = Math.round((Math.max(...spots.map(({ bottom }) => bottom)) - top) / height);
  const [firstColumn, firstRow] = lastCells(7, weeks);

  targets.forEach((target, n) => {
    const { x, y } = spots[n];
    const column = firstColumn + Math.round((x - left) / width);
    const from = squareAt(column, firstRow + Math.round((y - top) / height));

    const copy = document.createElement("div");
    copy.className = "flying";
    copy.style.cssText = `left: ${x}px; top: ${y}px; width: ${width}px; height: ${height}px`;
    document.body.append(copy);
    target.style.visibility = "hidden";
    const flight = copy.animate([
      { transform: `translate(${from.x - x}px, ${from.y - y}px) scale(${from.w / width}, ${from.h / height})`, background: from.colour },
      { transform: "none", background: frame.contentWindow.getComputedStyle(target).backgroundColor },
    ], { duration: 850, easing: "cubic-bezier(.76, 0, .18, 1)", fill: "both" });
    flight.onfinish = () => {
      target.style.visibility = "";
      copy.remove();
    };
  });
}

// ---- The bar above the demo ----

// Three things to try, one after the other. What the demo asks Beton for shows if somebody did it.
// The first two are on the page for Today. Nothing interrupts a story.
const HINTS = [
  { text: "Try it: tick off “Gym”.", doing: /^POST \/plan\/\d+\/done/, on: /app\/(day\/.*)?$/ },
  { text: "See? One thing done. Now pick another day.", doing: /^GET \/day\//, on: /app\/(day\/.*)?$/ },
  { text: "Now look back at the whole year.", doing: /^GET \/look-back\/\d+$/, on: /app\/(?!look-back)/ },
];
const LAST = { text: "That’s it. Now start your own.", on: /app\/(?!look-back)/ };

function guide(asked = "") {
  const step = HINTS.find(({ doing }) => doing.test(asked));
  if (step) step.done = true;
  const next = HINTS.find(({ done }) => !done);
  const { text: hint, on } = next ?? LAST;
  const page = find("iframe")?.contentWindow.location.pathname ?? "";  // the colour is asked for before there is a frame
  const text = on.test(page) ? hint : "";
  if (find("#hint").textContent !== text) find("#hint").textContent = text;
  find("#bar").classList.toggle("done", !next);
}

find("#story").onclick = () => {
  const demo = find("iframe").contentWindow;
  const day = new demo.Date();
  day.setDate(day.getDate() - 60);  // in January, the year to look back at is the last one
  demo.location.assign(new URL(`app/look-back/${day.getFullYear()}`, location));
  demo.focus();  // for the arrow keys
};

async function copy(text, answer) {
  try {
    await navigator.clipboard.writeText(text);
  } catch {
    return answer("refused");
  }
  answer("copied");
}
for (const button of document.querySelectorAll(".command")) {
  let timer;
  const show = (answer) => {
    clearTimeout(timer);
    button.classList.toggle("copied", answer === "copied");
    find("#copied").textContent = answer === "refused" ? "Your browser said no. Type it." : "Copied. Paste it in a terminal.";
    find("#copied").hidden = !answer;
    find("#needs").hidden = Boolean(answer);
    if (answer) timer = setTimeout(show, 2200);
  };
  button.onclick = () => copy("uvx beton", show);
}
for (const button of document.querySelectorAll(".send")) {
  const url = new URL(".", location).href;
  const label = button.textContent;
  const show = (answer) => {
    button.textContent = answer === "copied" ? "Copied" : label;
    if (answer) setTimeout(show, 2200);
  };
  button.onclick = () => navigator.share ? navigator.share({ title: "Beton", url }).catch(() => {}) : copy(url, show);
}

// ---- Your colour, here and in the demo ----

for (const button of document.querySelectorAll("[data-pick]")) {
  button.onclick = () => {
    document.documentElement.dataset.colour = button.dataset.pick;
    for (const each of document.querySelectorAll("[data-pick]")) each.ariaPressed = each === button;
    if (ready) bringColour();
  };
}

async function bringColour() {
  const { colour } = document.documentElement.dataset;
  await fetch("app/settings/choices", { method: "POST", body: new URLSearchParams({ colour }) });
  const page = find("iframe")?.contentDocument.documentElement;
  if (page) page.dataset.colour = colour;
}

// ---- The size of the demo ----

// A whole day needs some height. In a low window, the demo gets a little smaller instead of being cut off.
const DAY_HEIGHT = 890;
const frameSpace = find("#window");
const isOnItsSide = matchMedia("(hover: none) and (max-height: 30rem)");
new ResizeObserver(() => {
  const isSmall = frameSpace.clientWidth < 720 || isOnItsSide.matches;
  const scale = isSmall ? 1 : Math.min(1, Math.max(.7, frameSpace.clientHeight / DAY_HEIGHT));
  frameSpace.style.setProperty("--scale", scale);
}).observe(frameSpace);

// ---- The real Beton, running in this browser ----

// The service worker brings what the demo asks for, the worker answers it.
const waiting = new Map();
let asks = 0;
const worker = new Worker(`worker.js?theme=${theme}&view=${isPhone.matches ? "week" : "month"}`, { type: "module" });
let start;
let isStarted = false;
const started = new Promise((done) => { start = done; });
const PATIENCE = 60_000;  // a slow phone needs a while to start Python
let stuck = setTimeout(giveUp, PATIENCE);
worker.onmessage = ({ data }) => {
  if (data.ready) {
    clearTimeout(stuck);
    isStarted = true;
    start();
  } else if (data.answer) {
    waiting.get(data.id).postMessage(data.answer);
    waiting.delete(data.id);
  } else if (data.error) {
    fail(data.error, !sessionStorage.failed);
  } else if (data.loaded && !ready && !failed) {
    clearTimeout(stuck);
    stuck = setTimeout(giveUp, PATIENCE);
    find("#status").textContent = `Loading the demo: ${Math.round(data.loaded * 100)}%`;
  }
};
worker.onerror = ({ message }) => fail(message ?? "The worker did not load.");

// Some connections neither break nor bring anything.
function giveUp() {
  fail("The network is too slow.");
}

// A file that broke off has a different error in every browser. So if it isn't clear what went wrong,
// it is worth another try, but only one.
function fail(error, isUnclear = false) {
  console.error(error);
  if (ready || failed) return;
  failed = true;
  go.classList.add("failed");
  const isLost = !navigator.onLine || /fetch|network|load|importing a module/i.test(error);  // the last one is from Safari
  canTryAgain = isLost || isUnclear;
  if (canTryAgain) {
    if (!isLost) sessionStorage.failed = true;
    find("#status").textContent = isLost ? "The connection was lost." : "The demo didn’t load.";
    go.textContent = "Try again.";
    addEventListener("online", () => location.reload());
    return;
  }
  find("#status").textContent = "The demo can’t run in this browser.";
  go.textContent = "See the pictures instead.";
}

// After Shift+reload, for example, a browser can leave the service worker out. Then there is no Beton
// in the frame, only 404.html. Loading the page once more brings the service worker back.
function loadAgain() {
  if (sessionStorage.again) return fail("The service worker is left out.");
  sessionStorage.again = true;
  location.reload();
}

async function load() {
  const { serviceWorker } = navigator;
  serviceWorker.onmessage = ({ data, ports }) => {
    if (!isStarted) return ports[0].postMessage(null);
    guide(`${data.method} ${data.path}`);
    waiting.set(++asks, ports[0]);
    worker.postMessage({ id: asks, ...data });
  };
  const inCharge = new Promise((done) => { serviceWorker.oncontrollerchange = done; });
  await serviceWorker.register("sw.js");
  if (!serviceWorker.controller) {
    (await serviceWorker.ready).active.postMessage("claim");  // it doesn't do that by itself after Shift+reload
    await inCharge;
  }

  await started;
  await bringColour();  // before the demo opens, so that it never shows another one
  const frame = document.createElement("iframe");
  frame.title = "Beton demo";
  frame.src = "app/";
  frame.onload = () => {
    if (frame.contentDocument.querySelector("#lost")) return loadAgain();
    guide();
    frame.contentDocument.addEventListener("click", save);
    if (ready || failed) return;
    sessionStorage.removeItem("again");
    sessionStorage.removeItem("failed");
    ready = true;
    if (frame.contentDocument.documentElement.dataset.colour !== document.documentElement.dataset.colour) bringColour();
    find("#status").textContent = "The demo is ready.";
    if (go.textContent !== "Now do a real one.") go.textContent = "Stop reading. Try it.";  // the first is for a full year
    if (wanted) enter();
    keepLook();
  };
  frameSpace.append(frame);
}
load().catch(fail);

// Once it is loaded, the demo works without a connection. The service worker keeps what gets fetched here.
async function keepLook() {
  const files = await (await fetch("app/static/look.json")).json();
  for (const file of files) fetch(`app/static/${file}`).catch(() => {});
}

// Browsers don't ask the service worker for downloads, so the page fetches the file itself.
async function save(event) {
  const link = event.target.closest("a[download]");
  if (!link || link.protocol === "blob:") return;
  event.preventDefault();
  const answer = await fetch(link.href);
  const [, name] = answer.headers.get("content-disposition").match(/filename="(.+)"/);
  const url = URL.createObjectURL(await answer.blob());
  Object.assign(document.createElement("a"), { href: url, download: name }).click();
  setTimeout(URL.revokeObjectURL, 60_000, url);
}
