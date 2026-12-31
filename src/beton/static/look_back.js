// Look back: draws your month, your year or all time, one screen at a time. The numbers come from look_back.py.
// Everything is drawn in one picture, so what you save is exactly what you see.

const find = (selector) => document.querySelector(selector);
const canvas = find("#look-back canvas");

if (canvas) {
  const screens = JSON.parse(find("#screens").textContent);
  const { kind, title, year, file } = canvas.dataset;
  const isMonth = kind === "month";
  const context = canvas.getContext("2d");
  const [WIDTH, HEIGHT, EDGE] = [canvas.width, canvas.height, 60];
  const [BLACK, INK, WHITE] = ["#101010", "#121212", "#ffffff"];
  const isCalm = matchMedia("(prefers-reduced-motion: reduce)");

  // Colours: the shades of the calendar in light mode, also when Beton itself is dark.

  function readColour(colour) {
    const probe = document.createElement("i");
    probe.style.cssText = `color-scheme: light; color: ${colour}`;
    canvas.after(probe);
    const found = getComputedStyle(probe).color;
    probe.remove();
    return found;
  }

  const SHADES = [0, 1, 2, 3, 4, 5].map((level) => readColour(`var(--level-${level})`));
  const [COLOUR, DARK] = [SHADES[4], SHADES[5]];
  const daysLikeThis = { 100: DARK };  // each shade is only looked up once
  const shadeOfDay = (shade) => daysLikeThis[shade] ??= readColour(`color-mix(in oklab, var(--colour) ${shade}%, var(--level-0))`);
  const PALE = readColour("color-mix(in oklab, var(--colour) 62%, #fff)");  // your colour on black
  const DEEP = readColour("color-mix(in oklab, var(--colour) 82%, #000)");  // what is missing, on your colour

  // Drawing

  let spoken = [];  // everything written on a screen, for screen readers

  const number = (value) => value.toLocaleString("en-GB");
  const days = (count) => (count === 1 ? "day" : "days");

  function setFont(size, weight = 680, tracking = -.055) {
    context.font = `${weight} ${size}px "Inter Tight", "Helvetica Neue", Helvetica, sans-serif`;
    context.letterSpacing = `${tracking * size}px`;
  }

  function widthOf(words, size, style = []) {
    setFont(size, ...style);
    return context.measureText(words).width;
  }

  const SMALL = [600, -.03];

  // Writes a line, smaller if it would not fit. Returns its size.
  function write(words, x, y, size, colour, { style = [], room = WIDTH - EDGE - x, right = false, silent = false } = {}) {
    const fitted = Math.min(size, size * room / widthOf(words, size, style));
    const width = widthOf(words, fitted, style);
    context.fillStyle = colour;
    context.fillText(words, right ? x - width : x - fitted * .02, y);
    if (!silent) spoken.push(words);
    return fitted;
  }

  // Whole pixels, so no lines show between squares.
  function box(x, y, width, height, colour) {
    const [left, top, right, bottom] = [x, y, x + width, y + height].map(Math.round);
    context.fillStyle = colour;
    context.fillRect(left, top, right - left, bottom - top);
  }

  // "Made with" and the name, which ends at `right`
  const name = [...document.querySelectorAll("#start .name path")].map((letter) => new Path2D(letter.getAttribute("d")));
  function writeMadeWith(right, base, colour) {
    write("Made with", right - 135, base, 30, colour, { style: SMALL, right: true, room: 260, silent: true });
    context.save();
    context.translate(right - 122, base - 22.5);
    context.scale(2.31, 2.31);
    context.fillStyle = colour;
    for (const letter of name) context.fill(letter, "evenodd");
    context.restore();
  }

  let behind;

  function paint(colour) {
    behind = colour;
    box(0, 0, WIDTH, HEIGHT, colour);
  }

  // The line at the top of every screen: which time it is about, and where it comes from.
  function sign(colour) {
    write(isMonth ? `${title} ${year}` : title, EDGE, 130, 44, colour, { style: [640, -.04], silent: true });
    writeMadeWith(WIDTH - EDGE, 130, colour);
  }

  // A large number or name with a line or two below it. Returns where they end.
  // While it counts, `now` is written in the size of the final number, so nothing jumps.
  function headline(words, lines, colour, { now = words, most = 460, top = 210, soft = colour } = {}) {
    const size = Math.min(most, most * (WIDTH - 2 * EDGE) / widthOf(words, most));
    const base = top + size * .73;
    setFont(size);
    const below = base + Math.max(96, context.measureText(words).actualBoundingBoxDescent + 64);  // a comma or a "p" needs room
    write(now, EDGE - size * .03, base, size, colour, { room: WIDTH });
    lines.forEach((line, row) => write(line, EDGE, below + row * 72, 60, soft, { style: [620, -.04] }));
    return below + (lines.length - 1) * 72 + 30;
  }

  // How far something is when each of `count` starts a little after the one before.
  const stagger = (progress, place, count, overlap = .5) =>
    Math.min(1, Math.max(0, (progress - (place / count) * (1 - overlap)) / overlap));

  const onShade = (level) => (level > 3 ? WHITE : INK);

  // The fewest columns with which this many squares fit in a height
  function columnsFor(count, room, least = 1) {
    let columns = least;
    while (Math.ceil(count / columns) * (WIDTH / columns) > room) columns++;
    return columns;
  }

  function drawWall(screen, { top, bottom, columns, left = 0, width = WIDTH, still, progress = 1, numbers = false }) {
    const offset = columns === 7 ? screen.weekday : 0;
    const rows = Math.ceil((screen.shades.length + offset) / columns);
    const [across, down] = [width / columns, (bottom - top) / rows];
    screen.shades.forEach((shade, day) => {
      if (day / screen.shades.length > progress) return;
      const place = day + offset;
      const [x, y] = [left + (place % columns) * across, top + Math.floor(place / columns) * down];
      box(x, y, across + .01, down + .01, shade === null ? still : shadeOfDay(shade));
      if (numbers) write(String(day + 1), x + 18, y + down - 20, 40, shade === null ? "#8a8a87" : shade < 80 ? INK : WHITE, { style: [620, -.03], silent: true });
    });
  }

  // The screens. `progress` goes from 0 to 1 while a screen arrives.

  const DRAW = {
    opening(_screen, progress) {
      paint(kind === "all" ? COLOUR : BLACK);
      if (kind === "all") {
        const size = Math.min(520, 520 * (WIDTH - 2 * EDGE) / widthOf("time", 520));
        const rise = (1 - progress) * 120;
        write("All", EDGE - size * .03, 900, size, WHITE, { room: WIDTH });
        write("time", EDGE - size * .03, 900 + size * .84 + rise, size, WHITE, { room: WIDTH });
      } else if (kind === "month") {
        const size = Math.min(330, 330 * (WIDTH - 2 * EDGE) / widthOf(title, 330));
        const step = Math.min(size * .86, 290);
        const lines = Math.floor(1480 / step);
        for (let line = 0; line < lines; line++) {
          if (stagger(progress, line, lines) === 0) continue;
          const shade = line === lines - 1 ? WHITE : SHADES[[5, 4, 3, 2, 1][Math.min(4, Math.floor(line * 5 / (lines - 1)))]];
          write(title, EDGE - size * .03, 1660 - (lines - 1 - line) * step, size, shade, { room: WIDTH, silent: line > 0 });
        }
      } else {
        const size = Math.min(1040, 1040 * (WIDTH - 60) / widthOf("20", 1040));
        const rise = (1 - progress) * 120;
        write(year.slice(0, 2), 30, 130 + size * .73, size, WHITE, { room: WIDTH, silent: true });
        write(year.slice(2), 30, 190 + size * 1.46 + rise, size, COLOUR, { room: WIDTH, silent: true });
        spoken.push(year);
      }
      write({ month: "My month, one square a day.", year: "My year, one square a day.", all: "All my days, one square each." }[kind], EDGE, 1835, 60, WHITE, { style: [620, -.04], room: 660 });
      writeMadeWith(WIDTH - EDGE, 1835, WHITE);
    },

    days(screen, progress) {
      paint(COLOUR);
      sign(WHITE);
      const top = headline(number(screen.count), [`of ${screen.of} days with something done`], WHITE, { now: number(Math.round(screen.count * progress)), most: 560 }) + 50;
      const columns = columnsFor(screen.of, HEIGHT - top, 7);
      const rows = Math.ceil(screen.of / columns);
      const size = WIDTH / columns;
      const height = Math.min(size, (HEIGHT - top) / rows);
      const start = HEIGHT - rows * height;
      for (let day = 0; day < screen.of; day++) {
        const isFilled = day < screen.count * progress;
        box((day % columns) * size, start + Math.floor(day / columns) * height, size - 4, height - 4, isFilled ? WHITE : DEEP);
      }
    },

    done(screen, progress) {
      paint(WHITE);
      sign(INK);
      const top = headline(number(screen.count), [screen.count === 1 ? "thing done" : "things done"], INK, { now: number(Math.round(screen.count * progress)) }) + 60;
      const most = Math.max(...screen.bars.map(({ value }) => value));
      const width = WIDTH / screen.bars.length;
      screen.bars.forEach(({ label, value }, place) => {
        const height = (HEIGHT - top - 40) * (value / most) * stagger(progress, place, screen.bars.length);
        const isBest = value === most;
        box(place * width, HEIGHT - height, width, height, isBest ? COLOUR : SHADES[place % 2 ? 1 : 2]);
        if (height < 100 || width < 60) return;
        write(Number(label) ? label : label.slice(0, 1), place * width + 14, HEIGHT - 34, 40, isBest ? WHITE : INK, { style: [640, -.03], room: width, silent: true });
        write(number(value), place * width + 14, HEIGHT - height + 46, 34, isBest ? WHITE : INK, { style: [640, -.04], room: width - 20, silent: true });
      });
    },

    weekday(screen, progress) {
      paint(BLACK);
      sign(WHITE);
      const best = Math.max(...screen.values);
      const top = headline(screen.name, ["is my busiest day of the week,", `with ${number(best)} things done on average`], WHITE, { most: 300, soft: "#a2a29f" }) + 60;
      const height = (HEIGHT - top) / 7;
      screen.values.forEach((value, place) => {
        const [y, isBest] = [top + place * height, value === best];
        const width = WIDTH * (value / best) * stagger(progress, place, 7);
        box(0, y, width, height, isBest ? COLOUR : "#ffffff" + (place % 2 ? "1c" : "2b"));
        write(screen.names[place], EDGE, y + height / 2 + 20, 56, WHITE, { style: [640, -.045], room: 500, silent: true });
        write(number(value), WIDTH - EDGE, y + height / 2 + 20, 56, isBest ? WHITE : "#a2a29f", { style: [640, -.045], right: true, room: 300, silent: true });
      });
    },

    day(screen, progress) {
      paint(DARK);
      sign(WHITE);
      const top = headline(screen.date, [`My fullest day, a ${screen.weekday}`, `with ${screen.count} things done`], WHITE, { most: 330 }) + 70;
      const room = HEIGHT - top;
      const columns = columnsFor(screen.count, room);
      const size = WIDTH / columns;
      const height = room / Math.ceil(screen.count / columns);
      for (let place = 0; place < screen.count; place++) {
        if (stagger(progress, place, screen.count, .1) === 0) continue;
        const [x, y] = [(place % columns) * size, top + Math.floor(place / columns) * height];
        const level = 1 + ((place + Math.floor(place / columns)) % 4);
        box(x, y, size, height, place === screen.count - 1 ? WHITE : SHADES[level]);
        write(String(place + 1), x + size * .08, y + height - size * .1, size * .34, place === screen.count - 1 ? INK : onShade(level), { room: size * .8, silent: true });
      }
    },

    streak(screen, progress) {
      paint(WHITE);
      sign(INK);
      const top = headline(number(screen.count), ["days in a row", `${screen.first} to ${screen.last}`], COLOUR, { now: number(Math.max(1, Math.round(screen.count * progress))), most: 560, soft: INK }) + 70;
      const columns = columnsFor(screen.count, HEIGHT - top, 3);
      const size = WIDTH / columns;
      const rows = Math.ceil(screen.count / columns);
      const height = (HEIGHT - top) / rows;
      for (let place = 0; place < screen.count * progress; place++) {  // goes back and forth, so it is one long line
        const row = Math.floor(place / columns);
        const column = row % 2 ? columns - 1 - (place % columns) : place % columns;
        const level = 1 + Math.floor(5 * place / screen.count);
        box(column * size, top + row * height, size - 4, height - 4, SHADES[level]);
      }
    },

    habits(screen, progress) {
      paint(COLOUR);
      sign(WHITE);
      const many = screen.rows.length;
      const top = headline(screen.rows[0].name, [`${number(screen.rows[0].count)} ${days(screen.rows[0].count)}. My strongest habit`], WHITE, { most: 330 }) + 50;
      const height = (HEIGHT - top) / many;
      screen.rows.forEach(({ name, count, days: done }, row) => {
        const y = top + row * height;
        const width = WIDTH / done.length;
        done.forEach((isDone, day) => {
          if (day / done.length <= progress) box(day * width, y + 100, width + .01, height - 100, isDone ? WHITE : DEEP);
        });
        write(name, EDGE, y + 72, 52, WHITE, { style: [640, -.045], room: 700, silent: row === 0 });
        write(number(count), WIDTH - EDGE, y + 72, 52, WHITE, { style: [640, -.045], right: true, room: 220, silent: row === 0 });
      });
    },

    words(screen, progress) {
      paint(SHADES[1]);
      sign(INK);
      const top = headline(number(screen.count), [screen.days === 1 ? "words in my journal, on one day" : `words in my journal, on ${screen.days} days`], INK, { now: number(Math.round(screen.count * progress)) }) + 80;
      const step = (HEIGHT - 80 - top) / screen.lines.length;
      const most = Math.max(...screen.lines);
      screen.lines.forEach((count, line) => {  // like a written page: one line for each week or day
        const width = (WIDTH - 2 * EDGE) * (count / most) * stagger(progress, line, screen.lines.length);
        if (count) box(EDGE, top + line * step, Math.max(width, 6), step * .55, count === most ? COLOUR : INK);
      });
    },

    ratings(screen, progress) {
      paint(DARK);
      sign(WHITE);
      const many = screen.rows.length;
      const [{ name, average }] = screen.rows;
      const top = headline(name, [`was ${number(average)} out of 5 on average`], WHITE, { most: 330 }) + 40;
      const height = (HEIGHT - top) / many;
      screen.rows.forEach((row, place) => {
        const base = top + (place + 1) * height;
        const level = many === 1 ? 4 : [4, 3, 2, 1, 0][place];
        const seen = row.curve.map((value, step) => [step, value]).filter(([, value]) => value !== null);
        const [first, last] = [seen[0][0], seen.at(-1)[0]];
        const x = (step) => ((step - first) / (last - first || 1)) * WIDTH;
        const label = 96;  // the curve stays above its name
        const y = (value) => base - (label + (height * .95 - label) * (value - 1) / 4) * progress;  // from 1 to 5, for every rating
        for (const [from, to] of runs(seen)) {
          context.beginPath();
          context.moveTo(x(seen[from][0]), base + 1);
          for (let point = from; point <= to; point++) context.lineTo(x(seen[point][0]), y(seen[point][1]));
          context.lineTo(x(seen[to][0]), base + 1);
          context.fillStyle = SHADES[level];
          context.fill();
        }
        if (place + 1 < many) box(0, base, WIDTH, HEIGHT - base, SHADES[level]);
      });
      screen.rows.forEach((row, place) => {
        const base = top + (place + 1) * height;
        const level = many === 1 ? 4 : [4, 3, 2, 1, 0][place];
        write(row.name, EDGE, base - 24, 52, onShade(level), { style: [640, -.045], room: 700, silent: place === 0 });
        write(number(row.average), WIDTH - EDGE, base - 24, 52, onShade(level), { style: [640, -.045], right: true, room: 220, silent: place === 0 });
      });
    },

    sleep(screen, progress) {
      paint(BLACK);
      sign(WHITE);
      const top = headline(`${number(screen.average)} h`, ["of sleep a night on average", `${screen.good} of ${screen.nights} nights had ${screen.enough} hours or more`], WHITE, { soft: "#a2a29f" }) + 60;
      const middle = (top + HEIGHT - 50) / 2;
      const most = Math.max(...screen.bars);
      const width = WIDTH / screen.bars.length;
      screen.bars.forEach((hours, place) => {  // from the middle in both directions, like a calm breath
        if (hours === null) return;
        const height = (HEIGHT - 50 - top) * (hours / most) * stagger(progress, place, screen.bars.length);
        box(place * width, middle - height / 2, width - 4, height, hours >= screen.enough ? COLOUR : PALE);
      });
    },

    together(screen, progress) {
      paint(WHITE);
      sign(INK);
      const line = { style: [640, -.045] };
      write("On days with", EDGE, 300, 88, INK, line);
      const size = write(screen.group, EDGE, 490, 210, COLOUR);
      const below = 490 + Math.max(110, size * .6);
      write(`my ${screen.rating.toLowerCase()} is higher`, EDGE, below, 88, INK, line);
      const [top, half] = [below + 90, WIDTH / 2];
      [[screen.with, "with", COLOUR, WHITE], [screen.without, "without", SHADES[1], INK]].forEach(([value, words, colour, on], side) => {
        const height = (HEIGHT - top) * (value / screen.with) * progress;
        box(side * half, HEIGHT - height, half, height, colour);
        if (progress < .6) return;
        write(number(value), side * half + 45, HEIGHT - 150, 290, on, { room: half - 80 });
        write(words, side * half + 52, HEIGHT - 60, 64, on, line);
      });
    },

    jobs(screen, progress) {
      paint(DARK);
      sign(WHITE);
      let top = headline(number(screen.count), [screen.count === 1 ? "job application" : "job applications"], WHITE, { now: number(Math.round(screen.count * progress)) }) + 66;
      const { count, replies, interviews, offers } = screen;
      const reached = [
        [offers, offers === 1 ? "offer" : "offers", WHITE],
        [interviews, interviews === 1 ? "interview" : "interviews", SHADES[1]],
        [replies, replies === 1 ? "reply" : "replies", SHADES[3]],
      ].filter(([some]) => some);
      let x = EDGE;
      for (const [some, name, colour] of reached.toReversed()) {
        box(x, top - 38, 40, 40, colour);
        const words = `${number(some)} ${name}`;
        write(words, x + 56, top, 52, WHITE, { style: [640, -.045] });
        x += 56 + widthOf(words, 52, [640, -.045]) + 48;
      }
      top += reached.length ? 60 : -40;
      const columns = columnsFor(count, HEIGHT - top);
      const [size, height] = [WIDTH / columns, (HEIGHT - top) / Math.ceil(count / columns)];
      for (let place = 0; place < count * progress; place++) {  // the ones that got furthest come first
        const colour = reached.find(([some]) => place < some)?.[2] ?? COLOUR;
        box((place % columns) * size, top + Math.floor(place / columns) * height, size - 6, height - 6, colour);
      }
    },

    also(screen, progress) {
      paint(WHITE);
      const top = 200;
      const height = (HEIGHT - top) / screen.rows.length;
      sign(INK);
      screen.rows.forEach(({ name, count }, place) => {
        const level = [4, 1, 5, 2][place];
        const y = top + place * height;
        box(0, y, WIDTH * stagger(progress, place, screen.rows.length), height, SHADES[level]);
        if (stagger(progress, place, screen.rows.length) < .7) return;
        const size = Math.min(320, height * .6);
        write(number(count), EDGE - size * .03, y + height - 110, size, onShade(level), { room: 900 });
        write(name, EDGE, y + height - 44, 52, onShade(level), { style: [640, -.045] });
      });
    },

    month(screen, progress) {
      paint(WHITE);
      sign(INK);
      const top = headline(screen.name, ["was my fullest month,", `with ${number(screen.count)} things done`], INK, { most: 330 }) + 60;
      drawWall(screen, { top, bottom: HEIGHT, columns: 7, still: "#f6f6f5", progress, numbers: true });
    },

    wall(screen, progress) {
      paint(BLACK);
      const bottom = HEIGHT - 343;
      drawWall(screen, { top: 0, bottom, columns: isMonth ? 7 : columnsFor(screen.shades.length, bottom), still: "#232323", progress, numbers: isMonth });
      const base = HEIGHT - 72;
      write(title, 48, base, 250, WHITE, { room: 540 });
      write(number(screen.count), WIDTH - 48, base - 108, 100, WHITE, { right: true, room: 380 });
      write(screen.count === 1 ? "thing done" : "things done", WIDTH - 48, base - 56, 34, WHITE, { style: SMALL, right: true, room: 380 });
      writeMadeWith(WIDTH - 48, base, "#a2a29f");
    },
  };

  // Pieces of a curve without a gap
  function runs(points) {
    const found = [];
    points.forEach(([step], place) => {
      if (place && step === points[place - 1][0] + 1) found.at(-1)[1] = place;
      else found.push([place, place]);
    });
    return found;
  }

  // Moving through the screens

  let shown = 0;
  let frame;

  function draw(progress) {
    spoken = [];
    DRAW[screens[shown].kind](screens[shown], progress);
  }

  function show(place) {
    if (!screens[place]) return;
    shown = place;
    cancelAnimationFrame(frame);
    draw(1);
    canvas.ariaLabel = spoken.join(" ");
    find("#told").textContent = canvas.ariaLabel;
    find("#look-back").style.setProperty("--behind", behind);
    find("#look-back").style.setProperty("--on", [WHITE, SHADES[1]].includes(behind) ? INK : WHITE);
    find("#earlier").ariaDisabled = shown === 0;  // unlike disabled, this keeps the keyboard on the button
    find("#later").ariaDisabled = shown === screens.length - 1;
    [...find("#progress").children].forEach((step, number) => step.classList.toggle("seen", number <= shown));
    if (isCalm.matches) return;

    const began = performance.now();
    const next = (now) => {
      const time = Math.min(1, Math.max(0, now - began) / 900);
      draw(1 - (1 - time) ** 3);
      if (time < 1) frame = requestAnimationFrame(next);
    };
    draw(0);
    frame = requestAnimationFrame(next);
  }

  let saved;

  function saySaved() {
    const button = find("#save-picture");
    button.style.minWidth = `${button.offsetWidth}px`;  // the other buttons stay where they are
    button.textContent = "Saved";
    find("#told").textContent = "Picture saved";
    clearTimeout(saved);
    saved = setTimeout(() => { button.textContent = "Save picture"; }, 1500);
  }

  function savePicture() {
    cancelAnimationFrame(frame);
    draw(1);  // never half a screen
    canvas.toBlob((picture) => {
      const link = document.createElement("a");
      link.href = URL.createObjectURL(picture);
      link.download = `${file}-${shown + 1}-${screens[shown].kind}.png`;
      link.click();
      saySaved();
      setTimeout(() => URL.revokeObjectURL(link.href), 1000);
    });
  }

  canvas.addEventListener("click", ({ clientX }) => {
    const { left, width } = canvas.getBoundingClientRect();
    show(shown + (clientX - left < width / 3 ? -1 : 1));
  });

  // A swipe on a phone
  let touched;
  canvas.addEventListener("touchstart", ({ touches }) => { touched = touches.length === 1 ? touches[0].clientX : undefined; }, { passive: true });
  canvas.addEventListener("touchend", (event) => {
    const moved = event.changedTouches[0].clientX - (touched ?? NaN);
    if (!(Math.abs(moved) > 40)) return;
    event.preventDefault();  // it is not a tap as well
    show(shown + (moved < 0 ? 1 : -1));
  });

  find("#earlier").addEventListener("click", () => show(shown - 1));
  find("#later").addEventListener("click", () => show(shown + 1));
  find("#save-picture").addEventListener("click", savePicture);

  addEventListener("keydown", (event) => {
    if (event.metaKey || event.ctrlKey || event.altKey) return;
    const step = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[event.key];
    if (step) show(shown + step);
    if (event.key.toLowerCase() === "s") savePicture();
  });

  // The names of your habits can need letters from the second font file, so ask for all of them.
  const letters = find("#screens").textContent + title;
  Promise.all([620, 680].map((weight) => document.fonts.load(`${weight} 100px "Inter Tight"`, letters))).finally(() => show(0));
}

// Close goes back to where you came from.
find("#leave").addEventListener("click", (event) => {
  if (!document.referrer.startsWith(location.origin)) return;
  event.preventDefault();
  history.back();
});
addEventListener("keydown", ({ key }) => { if (key === "Escape") find("#leave").click(); });
