// The name, drawn as solid blocks with thin cuts. Every letter is 10 wide and 10 high.

const box = (x, y, width, height) => `M${x} ${y}h${width}v${height}h${-width}z`;
const block = box(0, 0, 10, 10);

const LETTERS = [
  { shade: 5, path: block + box(3.4, 2.5, 3.6, 1.1) + box(3.4, 6.4, 3.6, 1.1) + box(8.9, 4.5, 1.1, 1) },
  { shade: 4, path: block + box(3.6, 2.5, 6.4, 1.1) + box(3.6, 6.4, 6.4, 1.1) },
  { shade: 3, path: box(0, 0, 10, 3.6) + box(2.9, 3.6, 4.2, 6.4) },
  { shade: 5, path: block + box(4.45, 2.6, 1.1, 4.8) },
  { shade: 4, path: block + box(3.1, 3.6, 1.1, 6.4) + box(5.8, 0, 1.1, 6.4) },
];
const STEP = 10.7;  // a letter and the gap after it

/** How wide the name is, compared to its height. */
export const nameWidth = ((LETTERS.length - 1) * STEP + 10) / 10;

/** A picture of the name. Its letters fall into place, and get another shade when you touch them. */
export function drawName(calm) {
  const add = (parent, tag, values) => {
    const element = document.createElementNS("http://www.w3.org/2000/svg", tag);
    for (const [key, value] of Object.entries(values)) element.setAttribute(key, value);
    return parent.appendChild(element);
  };
  const name = document.createElement("div");
  name.id = "name";
  const picture = add(name, "svg", { viewBox: `0 0 ${nameWidth * 10} 10`, role: "img", "aria-label": "Beton" });
  LETTERS.forEach(({ shade, path }, n) => {
    const place = add(picture, "g", { transform: `translate(${n * STEP})` });
    const letter = add(place, "path", { d: path, "fill-rule": "evenodd" });
    const colour = () => { letter.style.fill = `var(--level-${shade})`; };
    colour();
    letter.onpointerenter = () => {
      shade = shade === 5 ? 3 : shade + 1;
      colour();
      if (!calm) letter.animate([{ transform: "scale(1.15) rotate(-5deg)" }, { transform: "none" }], { duration: 400, easing: "cubic-bezier(.2, 1.6, .4, 1)" });
    };
    if (!calm) letter.animate([{ transform: "translateY(-200%)" }, { transform: "none" }], { duration: 420, delay: n * 90, easing: "cubic-bezier(.3, 1.3, .5, 1)", fill: "backwards" });
  });
  return name;
}
