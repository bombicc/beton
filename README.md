<h1><picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/name-dark.png">
  <img src="docs/name.png" width="370" alt="Beton">
</picture></h1>

**Your day on one page. Your year on one wall.**

Beton is a free, private journal and planner that runs on your own computer. Plan your day, tick things off, write down how it went. Every day becomes a square on your wall. Do nothing and it stays grey. Finish a lot and it turns deep blue.

**[Try it in your browser](https://bombicc.github.io/beton/)** with somebody else's year. There is nothing to install.

[![One day in Beton: film night gets planned, five things get ticked off and the black square of today turns deep blue. Then a line in the journal, a photo of two coffees, the whole year and dark mode](docs/demo.gif)](https://bombicc.github.io/beton/)

## Start your own year

Type this in a terminal:

```sh
uvx beton
```

This needs [uv](https://docs.astral.sh/uv/getting-started/installation/), a small free tool. Beton then opens in your browser, on Mac, Linux and Windows.

## One page a day

Your plan, your journal and your habits are next to the month they belong to. Type `18:00 Gym` and it's in the plan. Going is up to you. It comes in light and in dark, for those who plan at night.

![Today in dark mode: a month of blue squares next to the plan, the journal and a photo of a coffee](docs/today-dark.png)

## Look back

On which day do you get the most done? Is your mood better when you sleep more? Look back turns your month, your year or all time into a story, like Spotify Wrapped for your life. It starts after seven days with something done. Only you get to see it, unless you save a picture and show it off.

![Three pictures from Look back: the busiest day of the week, a better mood after enough sleep, and a whole year as a wall of blue squares](docs/look-back.png)

## Every coffee counts

Add photos to any day and find them all in one place. This journal is mostly coffee.

![Photos of coffee, sorted by month](docs/photos.jpg)

## Plan it, do it, see how it went

See your whole year on one screen. Or open the week and drag today's problems to Thursday.

<p>
  <picture><source media="(prefers-color-scheme: dark)" srcset="docs/year-dark.png"><img src="docs/year.png" width="408" alt="Twelve months of days in shades of blue"></picture>
  <picture><source media="(prefers-color-scheme: dark)" srcset="docs/week-dark.png"><img src="docs/week.png" width="408" alt="Seven days with their plans and two follow-ups on job applications"></picture>
</p>

Insights compares what you planned with what you really did. Habits shows your streaks, your mood and your sleep.

<p>
  <picture><source media="(prefers-color-scheme: dark)" srcset="docs/insights-dark.png"><img src="docs/insights.png" width="408" alt="Charts of what was planned and done, and of the best weekdays"></picture>
  <picture><source media="(prefers-color-scheme: dark)" srcset="docs/habits-dark.png"><img src="docs/habits.png" width="408" alt="Thirty days of reading, exercise and stretching as strips of colour"></picture>
</p>

## Make it yours

Three colours to choose from, or pick your own. Your habits, ratings and evening questions are up to you too.

![The same three weeks in blue, rust, green and purple](docs/colours.png)

There is more inside, and what you don't need you can switch off:

- **Tasks** for everything that isn't today's problem yet.
- **Goals** that keep count for you, or your own that you tick off.
- **Jobs** for your applications, from sent to offer.
- **Learning** for courses and books, finished or not.
- **Notes** for the rest.
- **Evening review** to close the day and move what's left to tomorrow.
- **Search** that jumps to the exact word.

## Fair questions

**Where is my journal?** In a folder on your computer. Beton never sends it anywhere.

**Is there a password?** No. Lock your computer.

**Does it work on my phone?** The [demo](https://bombicc.github.io/beton/) does. Your own journal stays on your computer.

**Can I leave?** Yes. Export puts everything in one zip, photos included.

**How do I stop it?** Press `Ctrl+C` in the terminal.

**How do I update it?** Run `uvx beton@latest`. Your journal stays as it is.

## Work on the code

Besides uv you need [git](https://git-scm.com/downloads) and [just](https://just.systems/man/en/packages.html):

```sh
git clone https://github.com/bombicc/beton.git
cd beton
just run
```

This opens your real journal, unless you set `BETON_DATA_DIR` to another folder. `just` lists the other commands.

[MIT](LICENSE) licence. The font is Inter Tight, under the SIL Open Font License.
