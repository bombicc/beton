// The start screen: shown the first time each day, when you have been away, and with Sleep.
// Any key or click brings the page back exactly as you left it.
// This runs before the page is drawn, so the page never flashes first.

{
  const MINUTES_UNTIL_AWAY = 5;

  const page = document.documentElement;
  const isAutomatic = () => page.dataset.start === "on";
  const isShown = () => page.classList.contains("away");
  const day = () => new Date().toLocaleDateString("sv");
  let lastUsed = Date.now();

  function greet() {
    const screen = document.getElementById("start");
    const now = new Date();
    const hour = now.getHours();
    const part = hour >= 5 && hour < 12 ? "morning" : hour >= 12 && hour < 18 ? "afternoon" : "evening";
    screen.querySelector("strong").textContent = `Good ${part}`;
    screen.querySelector("span").textContent = now.toLocaleDateString("en-GB", { weekday: "long", day: "numeric", month: "long" });
    screen.querySelector("time").textContent = now.toTimeString().slice(0, 5);
  }

  function show() {
    page.classList.add("away");
  }

  function hide() {
    localStorage.setItem("started", day());
    page.classList.remove("away");
  }

  if (isAutomatic() && localStorage.getItem("started") !== day()) show();
  addEventListener("DOMContentLoaded", greet);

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
    greet();
    if (isAutomatic() && !isShown() && Date.now() - lastUsed > MINUTES_UNTIL_AWAY * 60_000) show();
  }, 5_000);
}
