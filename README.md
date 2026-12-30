<h1><picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/name-dark.png">
  <img src="docs/name.png" width="370" alt="Beton">
</picture></h1>

**Your day on one page. Your year on one wall.**

Plan your day, tick things off, write down how it went. Every day becomes a square on your wall. Do nothing and it stays grey. Finish a lot and it turns deep blue.

Beton is a private journal and planner on your own computer. No account, no cloud.

**[Try it in your browser](https://bombicc.github.io/beton/)** with somebody else's year. There is nothing to install.

[![The website: days get painted blue, then Beton slides in and the gym gets ticked off](docs/demo.gif)](https://bombicc.github.io/beton/)

Ready for your own year? Type this in a terminal:

```sh
uvx beton
```

This needs [uv](https://docs.astral.sh/uv/getting-started/installation/), a small free tool. Beton then opens in your browser, on Mac, Linux and Windows.

<p><picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/today-dark.png">
  <img src="docs/today.png" alt="A month of blue squares next to today, with its plan, its journal and a photo of a coffee">
</picture></p>

## Look back

On which day do you get the most done? Is your mood better when you sleep more? Look back turns your month, your year or all time into a story, like Spotify Wrapped for your life. It starts after seven days with something done. Only you get to see it, unless you save a picture and show it off.

![Three pictures from Look back: the busiest day of the week, a better mood after enough sleep, and a whole year as a wall of blue squares](docs/look-back.png)

## Every coffee counts

Add photos to any day and find them all in one place. This journal is mostly coffee.

![Photos of coffee, sorted by month](docs/photos.jpg)

## Plan it, do it, see how it went

See your whole year on one screen, here in dark mode. Or open the week and drag today's problems to Thursday.

<p>
  <img src="docs/year-dark.png" width="408" alt="Twelve months of days in shades of blue on black">
  <img src="docs/week.png" width="408" alt="Seven days with their plans and three follow-ups on job applications">
</p>

Insights compares what you planned with what you really did. Habits shows your streaks, your mood and your sleep.

<p>
  <img src="docs/insights.png" width="408" alt="Charts of what was planned and done, and of the best weekdays">
  <img src="docs/habits.png" width="408" alt="Thirty days of habits, moods and sleep as strips of colour">
</p>

Also inside: tasks, job applications, goals, notes, courses, an evening review, and a search that jumps to the exact word. Don't need something? Switch it off. The colour, habits, ratings and evening questions are yours to choose.

## It stays yours

Your journal is a folder on your computer, and Beton never sends it anywhere. There is no password either, so lock your computer. Want to leave? Export puts everything in one zip, photos included.

Press `Ctrl+C` in the terminal to stop Beton. Run `uvx beton@latest` to get the newest version. Your journal stays as it is.

## Change it

Want to work on the code? Besides uv you need [git](https://git-scm.com/downloads) and [just](https://just.systems/man/en/packages.html):

```sh
git clone https://github.com/bombicc/beton.git
cd beton
just run
```

This opens your real journal, unless you set `BETON_DATA_DIR` to another folder. `just` lists the other commands.

[MIT](LICENSE) licence. The font is Inter Tight, under the SIL Open Font License.
