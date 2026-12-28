// The start screen: shown the first time each day, and when you have been away.
// Any key or click brings the page back exactly as you left it.

{
  const MINUTES_UNTIL_AWAY = 5;

  const screen = document.getElementById("start");
  const isShown = () => screen.classList.contains("shown");
  const day = () => new Date().toLocaleDateString("sv");
  let lastUsed = Date.now();

  function greet() {
    const now = new Date();
    const hour = now.getHours();
    const part = hour >= 5 && hour < 12 ? "morning" : hour >= 12 && hour < 18 ? "afternoon" : "evening";
    screen.querySelector("strong").textContent = `Good ${part}`;
    screen.querySelector("span").textContent = now.toLocaleDateString("en-GB", { weekday: "long", day: "numeric", month: "long" });
    screen.querySelector("time").textContent = now.toTimeString().slice(0, 5);
  }

  function show() {
    if (document.documentElement.dataset.start === "off") return;
    greet();
    screen.classList.add("shown");
  }

  function hide() {
    localStorage.setItem("started", day());
    screen.classList.remove("shown");
  }

  if (localStorage.getItem("started") !== day()) show();

  for (const name of ["pointermove", "pointerdown", "wheel", "keydown"]) {
    addEventListener(name, () => { lastUsed = Date.now(); }, { capture: true, passive: true });
  }

  screen.addEventListener("click", hide);

  // The key only opens the page. It must not also type or press something there.
  addEventListener("keydown", (event) => {
    if (!isShown() || event.metaKey || event.ctrlKey) return;
    event.preventDefault();
    event.stopPropagation();
    hide();
  }, { capture: true });

  setInterval(() => {
    if (isShown()) greet();
    else if (Date.now() - lastUsed > MINUTES_UNTIL_AWAY * 60_000) show();
  }, 5_000);
}
