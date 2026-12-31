// The start screen: shown the first time each day, when you have been away, and with Sleep.
// Any key or click brings the page back exactly as you left it.
// This runs before the page is drawn, so the page never flashes first.

{
  const page = document.documentElement;
  const isShown = () => page.classList.contains("away");
  const day = () => new Date().toLocaleDateString("sv");
  let lastUsed = Date.now();
  let hidden = 0;

  function tellTime() {
    const screen = document.getElementById("start");
    const now = new Date();
    screen.querySelector("span").textContent = now.toLocaleDateString("en-GB", { weekday: "long", day: "numeric", month: "long" });
    const hours = page.dataset.clock === "12" ? now.getHours() % 12 || 12 : String(now.getHours()).padStart(2, "0");
    screen.querySelector("time").textContent = `${hours}:${String(now.getMinutes()).padStart(2, "0")}`;
  }

  function show() {
    document.querySelector("dialog[open]")?.close();  // it would lie on top of the clock
    page.classList.add("away");
  }

  function hide() {
    localStorage.setItem("started", day());
    page.classList.remove("away");
    hidden = Date.now();
  }

  // The second half of a double click must not press something on the page.
  for (const name of ["pointerdown", "mousedown", "click"]) {
    addEventListener(name, (event) => {
      if (isShown() || Date.now() - hidden > 400) return;
      event.preventDefault();
      event.stopImmediatePropagation();
    }, { capture: true });
  }

  if (location.pathname === "/welcome") localStorage.setItem("started", day());  // no clock on the first day
  if (page.dataset.start === "true" && localStorage.getItem("started") !== day()) show();
  addEventListener("DOMContentLoaded", tellTime);

  for (const name of ["pointermove", "pointerdown", "wheel", "keydown"]) {
    addEventListener(name, () => { lastUsed = Date.now(); }, { capture: true, passive: true });
  }

  addEventListener("click", ({ target }) => {
    if (target.closest("#sleep")) show();
    if (target.closest("#start")) hide();
  });

  // The key only opens the page. It must not also type or press something there.
  addEventListener("keydown", (event) => {
    if (!isShown() || event.metaKey || event.ctrlKey) return;
    event.preventDefault();
    event.stopPropagation();
    if (!event.repeat) hide();  // holding the key on Sleep must not open the page again
  }, { capture: true });

  setInterval(() => {
    tellTime();
    const minutes = Number(page.dataset.idle);  // 0 means never
    if (minutes && !isShown() && Date.now() - lastUsed > minutes * 60_000) show();
  }, 5_000);
}
