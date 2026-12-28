// Pages move the way you go in the menu. This runs before the page is drawn. The rest is in motion.css.

{
  const place = () => [...document.querySelectorAll("#menu > a")].findIndex((link) => link.matches("[aria-current]"));
  addEventListener("pageswap", () => sessionStorage.setItem("place", place()));
  addEventListener("pagereveal", () => {
    const [from, to] = [Number(sessionStorage.getItem("place")), place()];
    document.documentElement.style.setProperty("--way", Math.min(from, to) < 0 ? 0 : Math.sign(to - from));
  });
}
