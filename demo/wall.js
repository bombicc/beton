// The first screen: a headline on a wall of days that you can paint.

import { drawName, nameWidth } from "./name.js";

const HEADLINES = [
  "Tomorrow is Monday. You’ll waste that one too.",
  "You said Monday. It’s Monday. Look at you.",
  "One day in, and you’ve already quit.",
  "You have done nothing since Monday. We both know it.",
  "You’re not busy. You’re scrolling.",
  "Five days. Name one thing you finished.",
  "You’ll do nothing today and call it rest.",
];
const EXCUSES = [
  "Too tired.", "Coffee first.", "Taxes. Tomorrow.", "Made a plan to plan.",
  "It’s raining.", "One more episode.", "Taxes. Still tomorrow.", "It might rain.",
];
const GYM = ["Gym?\nAfter lunch.", "Gym?\nTomorrow.", "Gym?\nMonday. Of course."];
const JANUARY = [4, 5, 4, 5, 3, 4, 2, 3, 1, 0, 0, 1];  // everybody's year: a strong start, and then nothing
const BLUE = 4;

export const find = (what) => document.querySelector(what);
const wishes = new URLSearchParams(location.search);  // ?day=0 to 6 and ?mode=dark show the other versions
export const theme = wishes.get("mode") ?? (matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light");
if (wishes.has("mode")) document.documentElement.style.colorScheme = theme;
export const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
const firstDark = theme === "dark" ? 5 : 4;  // from this shade on, letters on it change their colour

const now = new Date();
const year = now.getFullYear();
const dayOfYear = (month, day) => Math.round((Date.UTC(year, month, day) - Date.UTC(year, 0, 1)) / 864e5);
const today = dayOfYear(now.getMonth(), now.getDate());

const wall = find("#wall");
const headlines = document.querySelectorAll("h1");
const name = drawName(calm);
wall.append(name);
const addSquare = () => wall.appendChild(document.createElement("i"));
const days = Array.from({ length: dayOfYear(12, 1) }, () => ({ square: addSquare(), level: 0, deepest: 5 }));
let nextYear = [];  // squares that fill up the last row

// ---- The grid and the headline ----

let columns, rows;
let nameColumns, nameRows;  // the name takes the first cells of the first rows
let cells;  // the column and row of every day
let recolouring;

function measure() {
  const { width, height } = wall.getBoundingClientRect();
  nameRows = width > 720 && height < 330 ? 2 : 3;
  const edge = parseFloat(getComputedStyle(headlines[0].parentElement).paddingLeft);
  let best = Infinity;
  for (let across = 14; across < 60; across++) {
    let down = Math.ceil(days.length / across);  // without the name, so there is always enough room for it
    const nameAcross = Math.ceil((edge + height / down * nameRows * .7 * nameWidth) / (width / across) + .4);
    const taken = nameAcross * nameRows;
    down = Math.ceil((days.length + taken) / across);
    const spare = across * down - days.length - taken;
    const flaws = Math.abs(Math.log(width / across / (height / down))) + spare * .03;
    if (nameAcross < across && flaws < best) [best, columns, rows, nameColumns] = [flaws, across, down, nameAcross];
  }
  const all = Array.from({ length: columns * rows }, (_, cell) => [cell % columns, Math.floor(cell / columns)]);
  cells = all.filter(([column, row]) => row >= nameRows || column >= nameColumns);
  for (const square of nextYear) square.remove();
  nextYear = cells.splice(days.length).map(addSquare);
  if (finished) fillNextYear();
  find("#year").style.setProperty("--name", `${height / rows * nameRows}px`);
  name.style.gridArea = `1 / 1 / span ${nameRows} / span ${nameColumns}`;
  for (const [key, value] of Object.entries({ columns, rows })) wall.style.setProperty(`--${key}`, value);
  fitHeadline();
  if (!finished) keepReadable();
  recolour();
}

function say(headline) {
  for (const h1 of headlines) h1.textContent = headline;
}

// As large as it fits
function fitHeadline() {
  const [h1] = headlines;
  const room = (1 - nameRows / rows) * wall.clientHeight * .84;
  let size = wall.clientWidth * (wall.clientWidth < 720 ? .16 : .12);
  do {
    size *= .97;
    for (const each of headlines) each.style.fontSize = `${size}px`;
  } while (size > 20 && (h1.offsetHeight > room || h1.scrollWidth > h1.clientWidth));
}

/** The number of the day in this column and row, if there is one. */
function dayAt(column, row) {
  if (column < 0 || column >= columns || row < 0) return undefined;
  if (row < nameRows && column < nameColumns) return undefined;
  const n = row * columns + column - nameColumns * Math.min(row + 1, nameRows);
  return days[n] && n;
}

// Squares behind the headline stay light, so that its letters keep one colour
function keepReadable() {
  const { x, y, width, height } = wall.getBoundingClientRect();
  const [w, h] = [width / columns, height / rows];
  const text = document.createRange();
  text.selectNodeContents(headlines[0]);
  const lines = [...text.getClientRects()];
  days.forEach((day, n) => {
    const [column, row] = cells[n];
    const [left, top] = [x + column * w, y + row * h];
    const behind = lines.some((line) => left < line.right && left + w > line.left && top < line.bottom && top + h > line.top);
    day.deepest = behind ? firstDark - 1 : 5;
    if (day.level > day.deepest) colour(n, day.deepest);
  });
}

// The headline is there twice, in black and white. The white one only shows on dark squares.
function recolour() {
  recolouring = 0;
  const [w, h] = [wall.clientWidth / columns, wall.clientHeight / rows];
  const dark = days.map(({ level }, n) => {
    const [column, row] = cells[n];
    return level >= firstDark || (finished && n === today) ? `M${column * w} ${row * h}h${w}v${h}h${-w}z` : "";
  });
  find(".on-dark").style.clipPath = `path("M0 0${dark.join("")}")`;
}

// ---- Painting ----

let done = 0;
let started;
let finished = false;
let excuse;
let asked = 0;

function colour(n, level) {
  const day = days[n];
  if (day.level === level) return;
  done += Boolean(level) - Boolean(day.level);
  day.level = level;
  day.square.style.background = `var(--level-${level})`;
  if (!calm) {
    const jump = [{ transform: "scale(1.6)", zIndex: 1 }, { transform: "none", zIndex: 1 }];
    day.square.animate(jump, { duration: 350, easing: "cubic-bezier(.2, 1.6, .4, 1)" });
  }
  recolouring ||= requestAnimationFrame(recolour);
}

function paint(n, deeper = days[n].level ? 1 : 2 + (n * 7 % 5) % 2) {
  if (finished || n === today) return;  // today is for the gym
  started ??= performance.now();
  colour(n, Math.min(days[n].deepest, days[n].level + deeper));
  if (done > days.length - 30) finish();  // nobody enjoys hunting for the last few
  else count();
}

function count() {
  const text = EXCUSES[Math.floor(done / 40) % EXCUSES.length];
  if (excuse?.text !== text) {
    const grey = days.findIndex(({ level }, n) => !level && n !== today && n > done * 5 % days.length);
    const date = new Date(year, 0, 1 + Math.max(grey, 0));
    excuse = { text, day: date.toLocaleDateString("en-GB", { day: "numeric", month: "short" }) };
  }
  find("#count").textContent = `${done} days done.\n${excuse.day}: “${excuse.text}”`;
}

// The whole wall turns blue, except for today
function finish() {
  finished = true;
  const seconds = Math.max(2, Math.round((performance.now() - started) / 1000));
  say(`${days.length - 1} days in ${seconds} seconds. You still skipped the gym.`);
  fitHeadline();
  find("#count").textContent = "Every day done,\nexcept today.";
  if (!find("#go").classList.contains("failed")) find("#go").textContent = "Now do a real one.";
  days[today].square.classList.add("gym");
  days.forEach((_, n) => n !== today && setTimeout(colour, calm ? 0 : 200 + n * 2, n, BLUE));
  fillNextYear();
}

function fillNextYear() {
  for (const square of nextYear) square.style.background = `var(--level-${BLUE})`;
}

function askAgain() {
  find("#count").textContent = GYM[Math.min(asked++, GYM.length - 1)];
}

// ---- Mouse, finger and keyboard ----

let last;  // where the pointer was
let under = new Set();  // the days that are under it

function spot({ clientX, clientY }) {
  const { x, y, width, height } = wall.getBoundingClientRect();
  return [(clientX - x) / width * columns, (clientY - y) / height * rows];
}

function brush([x, y]) {
  const reach = Math.max(.1, 16 / (wall.clientWidth / columns));
  const touched = new Set();
  for (const dx of [-reach, reach]) {
    for (const dy of [-reach, reach]) {
      const n = dayAt(Math.floor(x + dx), Math.floor(y + dy));
      if (n !== undefined) touched.add(n);
    }
  }
  for (const n of touched) if (!under.has(n)) paint(n);
  under = touched;
}

function splash([x, y]) {
  const size = columns > 25 ? 3.6 : 2.5;
  days.forEach((_, n) => {
    const [column, row] = cells[n];
    const far = Math.hypot(column + .5 - x, row + .5 - y);
    if (far < size) setTimeout(paint, calm ? 0 : far * 45, n, Math.ceil((size - far) / 1.2));
  });
}

wall.onpointermove = (event) => {
  const to = spot(event);
  const from = last ?? to;
  const steps = Math.ceil(Math.hypot(to[0] - from[0], to[1] - from[1]) * 2) || 1;
  for (let step = 1; step <= steps; step++) brush(from.map((at, axis) => at + (to[axis] - at) * step / steps));
  last = to;
};
wall.onpointerdown = (event) => {
  if (event.button) return;
  last = spot(event);
  if (!finished) splash(last);
  else if (event.target === days[today].square) askAgain();
};
wall.onpointerleave = wall.onpointerup = wall.onpointercancel = () => {
  last = undefined;
  under.clear();
};

let here = Math.floor(days.length / 2);
wall.onkeydown = (event) => {
  const [column, row] = cells[here];
  const next = {
    ArrowLeft: here - 1, ArrowRight: here + 1, ArrowUp: dayAt(column, row - 1), ArrowDown: dayAt(column, row + 1),
  }[event.key];
  if (event.key !== " " && !event.key.startsWith("Arrow")) return;
  event.preventDefault();
  days[here].square.classList.remove("here");
  if (days[next]) here = next;
  days[here].square.classList.add("here");
  if (event.key !== " ") paint(here);
  else if (!finished) splash(cells[here].map((at) => at + .5));
  else if (here === today) askAgain();
};

say(HEADLINES[wishes.get("day") ?? now.getDay()]);
measure();
new ResizeObserver(measure).observe(wall);
document.fonts.ready.then(measure);
JANUARY.forEach((level, n) => level && n !== today && setTimeout(() => days[n].level || colour(n, level), calm ? 0 : 600 + n * 70));

/** The square in this column and row, and where it is on the screen. For the way into the demo. */
export function squareAt(column, row) {
  const { x, y, width, height } = wall.getBoundingClientRect();
  const [w, h] = [width / columns, height / rows];
  const square = days[dayAt(column, row)]?.square ?? nextYear[0] ?? wall;
  return { x: x + column * w, y: y + row * h, w, h, colour: getComputedStyle(square).backgroundColor };
}
export const lastCells = (across, down) => [columns - across, Math.max(0, rows - down)];
