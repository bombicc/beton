# Beton

**Your day on one page. Your year on one wall.**

![The calendar next to the open day, with its plan, journal and habits](docs/today.png)

Every day is a square. Do nothing and it stays grey. Do a lot and it turns deep blue.

It all lives on your own computer. No account, no cloud, nobody reading over your shoulder.

| **Your year**, all at once | **Dark mode**, for night owls |
|---|---|
| ![Twelve months of days in shades of blue](docs/year.png) | ![The same day in dark mode](docs/today-dark.png) |
| **Your week**. Drag today's problems to Thursday | **Jobs**, from Saved to, hopefully, Offer |
| ![Seven days with their plans and interviews](docs/week.png) | ![Job applications in columns from Saved to Offer](docs/jobs.png) |
| **Insights** into what you really finish | **Habits**, and how you felt |
| ![Charts of finished plans, best weekdays and what goes together](docs/insights.png) | ![Thirty days of habits and moods as strips of colour](docs/habits.png) |
| **Photos**, month by month | **A start screen** for a calm morning |
| ![Pictures sorted by month](docs/photos.png) | ![A large clock over the blurred calendar](docs/start.png) |

Also inside: tasks, goals, notes, courses, an evening review, and a search that jumps to the exact word. Switch off what you don't need, and make the rest yours: any colour you like, bigger text, your own habits, ratings, questions and order.

## Get it

Install [uv](https://docs.astral.sh/uv/getting-started/installation/), a small free tool that runs Python apps. Then:

```sh
uvx beton
```

That's it. Beton opens in your browser, on Mac, Linux and Windows. `Ctrl+C` stops it, and `uvx beton@latest` updates it. Your journal has its own folder, so an update never touches it.

## Change it

With [git](https://git-scm.com/downloads) and [just](https://just.systems/man/en/packages.html) next to uv:

```sh
git clone https://github.com/Flacarel/beton.git
cd beton
just run
```

`just` lists the other commands.

[MIT](LICENSE) licence. The font is Inter Tight, under the SIL Open Font License.
