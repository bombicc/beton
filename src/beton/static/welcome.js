// Welcome: pick your colour, tick your pages, and see how they work. Every part waits until you press Next.

const find = (selector, inside = document) => inside.querySelector(selector);
const findAll = (selector, inside = document) => [...inside.querySelectorAll(selector)];
const [menu, stage, next] = [find("#menu"), find("#stage"), find("#next")];
const isCalm = matchMedia("(prefers-reduced-motion: reduce)");
const easing = "cubic-bezier(.76, 0, .18, 1)";

menu.inert = true;  // it only shows what you ticked

// Tools for the scenes. Another part may start before one is over: whatever is still waiting then stops.

let playing;
const STOPPED = Symbol("stopped");

async function wait(time) {
  const mine = playing;
  await new Promise((done) => setTimeout(done, isCalm.matches ? time / 3 : time));
  if (mine !== playing) throw STOPPED;
}

function animate(box, frames, duration, delay = 0) {
  if (!isCalm.matches) box.animate(frames, { duration, delay, easing, fill: "backwards" });
}

function say(title, text) {
  find("#say").innerHTML = `<h1>${title}</h1><p class="under">${text}</p>`;
}

function show(html) {
  stage.innerHTML = `<div>${html}</div><i class="finger"></i>`;
  place = null;
}

async function type(field, text) {
  field.classList.add("typing");
  for (const letter of text) {
    field.append(letter);
    await wait(1300 / Math.max(text.length, 24));
  }
  await wait(200);
  field.classList.remove("typing");
}

function add(list, html, where = "beforeend") {
  list.insertAdjacentHTML(where, html);
  const row = where === "beforeend" ? list.lastElementChild : list.firstElementChild;
  animate(row, [{ height: 0, opacity: 0 }, { height: `${row.offsetHeight}px`, opacity: 1 }], 320);
}

// Where something is on the stage
function spot(box) {
  const [inner, outer] = [box.getBoundingClientRect(), stage.getBoundingClientRect()];
  return { left: inner.x - outer.x, top: inner.y - outer.y, width: inner.width, height: inner.height };
}
const middle = ({ left, top, width, height }) => `translate(${left + width / 2}px, ${top + height / 2}px)`;

let place;  // of the finger

async function reach(to, time = 520) {
  const finger = find(".finger", stage);
  animate(finger, [{ transform: place ?? `${to} translate(6rem, 6rem)` }, { transform: to }], time);
  Object.assign(finger.style, { transform: to, opacity: 1 });
  place = to;
  await wait(time);
}

const letGo = () => { find(".finger", stage).style.opacity = 0; };

async function press(box) {
  await reach(middle(spot(box)));
  animate(find(".finger", stage), [{ scale: 1 }, { scale: .65 }, { scale: 1 }], 220);
  await wait(130);
  letGo();
}

// What you ticked goes into your day and gives it its colour.
async function fly(from, day, level) {
  const inPixels = (box) => Object.fromEntries(Object.entries(spot(box)).map(([side, size]) => [side, `${size}px`]));
  const square = document.createElement("i");
  square.className = "flying";
  Object.assign(square.style, inPixels(day), { background: `var(--level-${level})` });
  stage.append(square);
  animate(square, [{ ...inPixels(from), background: "var(--colour)" }, inPixels(day)], 520);
  await wait(520);
  day.className = `open level-${level}`;
  square.remove();
}

async function drag(card, column) {
  await reach(middle(spot(card)));
  const old = spot(card);
  column.classList.add("here");
  find("h2", column).after(card);
  const now = spot(card);
  animate(card, [{ translate: `${old.left - now.left}px ${old.top - now.top}px` }, { rotate: "-3deg" }, { translate: "0 0" }], 800);
  await reach(middle(now), 800);
  column.classList.remove("here");
  letGo();
}

function fill(bar, from, to, time) {
  animate(bar, [{ width: `${from}%` }, { width: `${to}%` }], time);
  bar.style.width = `${to}%`;
}

function fillMonth(month) {
  month.innerHTML = LEVELS.map((level) => `<i class="level-${level}"></i>`).join("");
  findAll("i", month).forEach((day, n) =>
    animate(day, [{ background: "var(--level-0)", scale: .8 }, { scale: 1 }], 380, 400 + 90 * (n % 7 + Math.floor(n / 7))));
}

// The scenes

const row = (time, text, more = "") => `<li><span class="tick"><i></i>${time && `<time>${time}</time>`}<span>${text}</span></span>${more}</li>`;
const rows = (...items) => `<ul class="rows">${items.join("")}</ul>`;
const LEVELS = [3, 5, 2, 4, 5, 1, 2, 4, 3, 5, 5, 3, 2, 1, 5, 4, 2, 5, 3, 4, 1, 3, 5, 4, 4, 5, 2, 3, 5, 3, 4, 5, 5, 2, 1];

const SCENES = {
  async today() {
    const week = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"].map((name, n) => `<b class="level-${n < 4 ? LEVELS[n] : 0} ${n === 4 ? "open" : ""}"><small>${name}</small>${4 + n}</b>`);
    say("Plan your day", "Type what you want to do, and when.");
    show(`<div class="days">${week.join("")}</div><h2>Today's plan</h2>${rows(row("07:30", "Gym"))}<div class="field" data-hint="Add something"></div><div class="page-of-today"></div>`);
    const [list, field, day] = [find("ul", stage), find(".field", stage), find(".days .open", stage)];
    await wait(900);
    await type(field, "18:00 Call mum");
    field.textContent = "";
    add(list, row("18:00", "Call mum"));
    await wait(1100);

    say("Tick off what you did", "Every tick gives your day more colour.");
    for (const [n, level] of [[0, 3], [1, 5]]) {
      const box = findAll(".tick i", list)[n];
      await press(box);
      box.closest("li").classList.add("done");
      await wait(150);
      await fly(box, day, level);
      await wait(650);
    }
    await wait(600);

    say("Write a line about it", "That's your journal. It stays on your computer.");
    field.hidden = true;
    await type(find(".page-of-today", stage), "We talked for an hour. I should call more often.");
  },

  async tasks() {
    say("Tasks wait for their day", "Write it down now and forget about it.");
    show(`<div class="field" data-hint="Add a task"></div><h2>Coming up</h2>${rows(row("", "Renew my passport", "<em>20 January</em>"))}<h2>Friday's plan</h2>${rows(row("07:30", "Gym"))}`);
    const [field, [later, friday]] = [find(".field", stage), findAll("ul", stage)];
    await wait(800);
    await type(field, "Pay the rent on Friday");
    field.textContent = "";
    add(later, row("", "Pay the rent", "<em>Friday</em>"), "afterbegin");
    await wait(1900);

    say("Then it's in your plan", "On Friday it's there, by itself.");
    await wait(500);
    const moving = findAll("li, h2", stage);
    const old = moving.map((each) => spot(each).top);
    find("em", later).textContent = "due today";
    friday.append(later.firstElementChild);
    moving.forEach((each, n) => animate(each, [{ translate: `0 ${old[n] - spot(each).top}px` }, { translate: "0 0" }], 750));
  },

  async habits() {
    const weeks = { Read: [0, 1, 3], Exercise: [1, 3], Stretch: [0, 2, 3] };
    say("Tick a habit, every day", "You see at once how your week is going.");
    show(Object.keys(weeks).map((name) => `<div class="week-of">${name}${"<i></i>".repeat(7)}<b>0</b></div>`).join(""));
    const tick = (week, day) => {
      const box = findAll("i", week)[day];
      box.className = "on";
      animate(box, [{ scale: .6 }, { scale: 1 }], 220);
      find("b", week).textContent++;
    };
    await wait(600);
    for (const day of [0, 1, 2, 3]) {
      for (const [n, days] of Object.values(weeks).entries()) if (days.includes(day)) tick(findAll(".week-of", stage)[n], day);
      await wait(260);
    }
    for (const week of findAll(".week-of", stage)) {
      await wait(220);
      await press(findAll("i", week)[4]);
      tick(week, 4);
    }
  },

  async notes() {
    say("Keep what has no day", "Ideas, lists, anything you want to find again.");
    show(`<div class="a-note"><strong></strong><p></p></div>`);
    await wait(500);
    await type(find("strong", stage), "Gift ideas");
    await type(find("p", stage), "A plant for Ana. The bread book for Dad. Something warm for Radu.");
  },

  async photos() {
    say("Your days in pictures", "Add a photo to a day, and you find it here by month.");
    show(`<div class="pictures"><p>January</p>${[1, 2, 3, 4, 5].map((n) => `<img src="${new URL(`welcome/${n}.webp`, import.meta.url)}" alt="">`).join("")}</div>`);
    await wait(500);
    for (const photo of findAll("img", stage)) {
      animate(photo, [{ opacity: 0, translate: "0 4rem", scale: .85 }, { opacity: 1, translate: "0 0", scale: 1 }], 480);
      photo.style.opacity = 1;
      await wait(330);
    }
  },

  async goals() {
    say("Goals fill in by themselves", "Say what you want to reach. Your days do the rest.");
    show(`<h2>Write on 5 days this week</h2><div class="so-far"><span>1</span> <small>of 5</small></div><div class="track"><b style="width: 20%"></b></div>`);
    const [count, bar] = [find(".so-far span", stage), find(".track b", stage)];
    await wait(900);
    for (const days of [2, 3, 4, 5]) {
      count.textContent = days;
      animate(count, [{ translate: "0 .25em", opacity: .2 }, { translate: "0 0", opacity: 1 }], 260);
      fill(bar, 20 * (days - 1), 20 * days, 450);
      await wait(620);
    }
    find("h2", stage).textContent = "Reached";
  },

  async jobs() {
    const card = (company, role, kind = "") => `<div class="card ${kind}">${company}<small>${role}</small></div>`;
    say("Follow every application", "Move it on when something happens.");
    show(`<div class="stages"><div><h2>Applied</h2>${card("Contoso", "Analyst", "yours")}${card("Fabrikam", "Developer")}</div><div><h2>Interview</h2>${card("Northwind", "Designer")}</div><div><h2>Offer</h2></div></div>`);
    await wait(700);
    for (const n of [1, 2]) {
      await drag(find(".yours", stage), find(".stages", stage).children[n]);
      await wait(700);
    }
  },

  async learning() {
    const course = (title, percent) => `<li><span>${title}</span><em>${percent}%</em></li>`;
    const bar = (percent) => `<div class="track"><b style="width: ${percent}%"></b></div>`;
    say("See how far you are", "Your courses and books, each with a bar to drag.");
    show(`${rows(course("SQL for beginners", 35))}${bar(35)}<br>${rows(course("Podcast in Spanish", 10))}${bar(10)}`);
    await wait(700);
    for (const [n, from, to] of [[0, 35, 80], [1, 10, 45]]) {
      const [track, count] = [findAll(".track", stage)[n], findAll("em", stage)[n]];
      const end = (percent) => middle({ ...spot(track), width: 2 * spot(track).width * percent / 100 });
      await reach(end(from));
      fill(track.firstElementChild, from, to, 800);
      reach(end(to), 800).catch(() => {});
      for (let step = 1; step <= 9; step++) {
        count.textContent = `${Math.round(from + (to - from) * step / 9)}%`;
        await wait(90);
      }
      letGo();
      await wait(250);
    }
  },

  async end() {
    say("Now it's your turn", "This is a month. Yours starts with one square today.");
    show(`<div class="a-month"></div>`);
    fillMonth(find(".a-month", stage));
  },
};

// From part to part

let parts = [];
let part = 0;

async function play(number) {
  part = number;
  playing = {};
  const isLast = part === parts.length - 1;
  findAll("#parts li").forEach((each, n) => each.classList.toggle("seen", n <= part));
  for (const link of findAll("#menu > a")) {
    if (link.pathname === parts[part].path) link.ariaCurrent = "page";
    else link.removeAttribute("aria-current");
  }
  next.textContent = isLast ? "Start my first day" : "Next";
  find("#skip").hidden = isLast;
  find("#again").hidden = !isLast;
  try {
    await SCENES[parts[part].scene]();
  } catch (error) {
    if (error !== STOPPED) throw error;
  }
}

function go(way) {
  if (!find("#film").hidden && parts[part + way]) play(part + way);
}

function open(section) {
  for (const each of findAll(".welcome > section")) each.hidden = each !== section;
  scrollTo(0, 0);
}

fillMonth(find("#hello .a-month"));
find("#hello .choices").addEventListener("change", ({ target }) => { if (target.name) fillMonth(find("#hello .a-month")); });  // not while you slide
find("#to-pages").addEventListener("click", () => {
  open(find("#pick"));
  find("#show-me").focus({ focusVisible: false });
});

find("#show-me").addEventListener("click", () => {
  const ticked = findAll("#pages :checked").map(({ value }) => ({ scene: value, path: `/${value}` }));
  parts = [{ scene: "today", path: "/" }, ...ticked, { scene: "end" }];
  find("#parts").innerHTML = parts.map((_, n) => `<li><button aria-label="Part ${n + 1}"></button></li>`).join("");
  findAll("#parts button").forEach((button, n) => button.addEventListener("click", () => play(n)));
  open(find("#film"));
  next.focus({ focusVisible: false });
  play(0);
});

next.addEventListener("click", ({ detail }) => {
  if (parts[part + 1]) go(1);
  else if (detail < 2) next.form.submit();  // not with the second half of a double click
});
find("#again").addEventListener("click", () => play(0));

document.addEventListener("keydown", ({ key }) => {
  if (key === "ArrowRight") go(1);
  if (key === "ArrowLeft") go(-1);
});
let start;
find("#film").addEventListener("touchstart", ({ touches }) => { start = touches[0]; }, { passive: true });
find("#film").addEventListener("touchend", ({ changedTouches: [end] }) => {
  const [x, y] = [start.clientX - end.clientX, start.clientY - end.clientY];
  if (Math.abs(x) > 50 && Math.abs(x) > 2 * Math.abs(y)) go(Math.sign(x));
});
