# Beton

**Your day on one page. Your year on one wall.**

A private journal and planner that runs on your own computer. No account, no cloud. Every day is a square. Do nothing and it stays grey. Finish a lot and it turns deep blue.

```sh
uvx beton
```

That's all, once you have [uv](https://docs.astral.sh/uv/getting-started/installation/), a small free tool that fetches the rest. Beton opens in your browser, on Mac, Linux and Windows.

<p><picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/today-dark.png">
  <img src="docs/today.png" alt="A month of blue squares next to today, with its plan, its journal and a photo of two coffees">
</picture></p>

## Look back

Your month, your year or all time as a story, once you have seven days to tell about. Like Spotify Wrapped, but for your life, and only you get to see it. Unless you save a picture and show it off.

![Three pictures from Look back: the busiest day of the week, a better mood after enough sleep, and a whole year as a wall of blue squares](docs/look-back.png)

## Every coffee counts

Add photos to any day, and find them all in one place.

![Photos of coffee, sorted by month](docs/photos.jpg)

## And the rest

Your year, here in dark mode. Your week, where you drag today's problems to Thursday.

<p>
  <img src="docs/year-dark.png" width="408" alt="Twelve months of days in shades of blue on black">
  <img src="docs/week.png" width="408" alt="Seven days with their plans and an interview">
</p>

What you planned, and what you really did. Your habits, and how you felt.

<p>
  <img src="docs/insights.png" width="408" alt="Charts of what was planned and done, and of the best weekdays">
  <img src="docs/habits.png" width="408" alt="Thirty days of habits, moods and sleep as strips of colour">
</p>

Also inside: tasks, job applications, goals, notes, courses, an evening review, and a search that jumps to the exact word. Switch off what you don't need, and make the rest yours: your own colour, habits, ratings and evening questions.

## It stays yours

Your journal is a folder on your computer. Beton tells you which one each time it starts, and never sends anything anywhere. There is no password either, so lock your computer. Want to leave? Export puts everything in one zip, photos included.

`Ctrl+C` in the terminal stops Beton. `uvx beton@latest` starts the newest version, and your journal stays as it is.

## Change it

Besides uv you need [git](https://git-scm.com/downloads) and [just](https://just.systems/man/en/packages.html):

```sh
git clone https://github.com/Flacarel/beton.git
cd beton
just run
```

This opens your real journal, unless you set `BETON_DATA_DIR` to another folder. `just` lists the other commands.

[MIT](LICENSE) licence. The font is Inter Tight, under the SIL Open Font License.
