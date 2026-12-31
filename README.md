<h1><picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/name-dark.png">
  <img src="docs/name.png" width="370" alt="Beton">
</picture></h1>

**Your day on one page. Your year on one wall.**

Beton is a free, private journal and planner that runs on your own computer. Plan your day, tick things off, write down how it went. Every day becomes a square on your wall. Do nothing and it stays grey. Do everything you planned and it turns deep blue.

**[Try it in your browser](https://bombicc.github.io/beton/)** with somebody else's year. There is nothing to install.

[![One day in Beton: film night gets planned, five things get ticked off, and the black square of today gets bluer with each of them, until everything is done and it is the darkest. Then a line in the journal, a photo of two coffees, two habits and the whole year](docs/demo.gif)](https://bombicc.github.io/beton/)

## Start your own year

Type this in a terminal:

```sh
uvx beton
```

This needs [uv](https://docs.astral.sh/uv/getting-started/installation/), a small free tool. Beton then opens in your browser, on Mac, Linux and Windows.

## One page a day

Type `18:00 Gym` and it's in your plan. Type `Gym tomorrow` and you feel better already. Going is up to you. Dark mode is for those who plan at night.

![Today in dark mode: a month of blue squares next to the plan, the journal and a photo of a coffee](docs/today-dark.png)

## Look back

Is your mood better when you sleep more? Look back turns your month or year into a story, like Spotify Wrapped for your life. It starts after seven days with something done.

![Three pictures from Look back: the busiest day of the week, a better mood after enough sleep, and a whole year as a wall of blue squares](docs/look-back.png)

## Every coffee counts

Add photos to any day. This journal is mostly coffee.

![Photos of coffee, sorted by month](docs/photos.jpg)

## Plan it, do it, see how it went

See your whole year on one screen. Or open the week and drag today's problems to Thursday.

<p>
  <picture><source media="(prefers-color-scheme: dark)" srcset="docs/year-dark.png"><img src="docs/year.png" width="408" alt="Twelve months of days in shades of blue"></picture>
  <picture><source media="(prefers-color-scheme: dark)" srcset="docs/week-dark.png"><img src="docs/week.png" width="408" alt="Seven days with their plans and two follow-ups on job applications"></picture>
</p>

Habits shows your week next to what's usual for you. Insights shows your year, and which weeks were better than your average.

<p>
  <picture><source media="(prefers-color-scheme: dark)" srcset="docs/insights-dark.png"><img src="docs/insights.png" width="408" alt="The days of the last months as blue squares, and a graph of the weeks above and below the average"></picture>
  <picture><source media="(prefers-color-scheme: dark)" srcset="docs/habits-dark.png"><img src="docs/habits.png" width="408" alt="A week of reading, exercise and stretching, ticked off day by day"></picture>
</p>

## Make it yours

Take one of three colours or pick your own. The habits, ratings and evening questions are yours too.

![The same three weeks in blue, rust, green and purple](docs/colours.png)

What you don't need, you can switch off:

- **Tasks** and **goals** for what isn't today's problem yet.
- **Jobs** for your applications, from sent to offer.
- **Learning** for courses and books, finished or not.
- **Evening review** to close the day and move what's left to tomorrow.
- **Notes** for the rest.

## Fair questions

**Where is my journal?** In a folder on your computer. Beton never sends it anywhere.

**Is there a password?** No. Lock your computer.

**What if I get stuck?** Open the Guide in the menu. It's short.

**Does it work on my phone?** Only the [demo](https://bombicc.github.io/beton/).

**Can I leave?** Yes. Export puts everything in one zip, photos included.

**How do I stop or update it?** `Ctrl+C` in the terminal stops it. `uvx beton@latest` gets the newest version, and your journal stays as it is.

## Work on the code

Besides uv you need [git](https://git-scm.com/downloads) and [just](https://just.systems/man/en/packages.html):

```sh
git clone https://github.com/bombicc/beton.git
cd beton
just run
```

This opens your real journal, unless you set `BETON_DATA_DIR` to another folder. `just` lists the other commands.

[MIT](LICENSE) licence. The font is Inter Tight, under the SIL Open Font License.
