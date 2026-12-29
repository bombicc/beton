# Beton

**Your day on one page. Your year on one wall.**

A private journal and planner that runs on your own computer. Every day is a square. Do nothing and it stays grey. Do a lot and it turns deep blue.

```sh
uvx beton
```

Beton opens in your browser, on Mac, Linux and Windows. All it needs is [uv](https://docs.astral.sh/uv/getting-started/installation/), a small free tool that runs Python apps.

![A month of blue squares next to today, with its plan, its journal and a photo of a coffee](docs/today.png)

## Look back

Your month, your year or all time as a story. Like Spotify Wrapped, but for your life, and only you get to see it. Unless you save a picture and show it off.

| ![How many days had something done](docs/look-back-days.png) | ![The busiest day of the week](docs/look-back-weekday.png) | ![A whole year as a wall of blue squares](docs/look-back-wall.png) |
|---|---|---|

## Every coffee counts

Add a photo to any day, and find them all in one place.

![Photos of coffee, sorted by month](docs/photos.jpg)

## And the rest

| Your year, here in dark mode | Your week. Drag today's problems to Thursday |
|:---|:---|
| ![Twelve months of days in shades of blue on black](docs/year-dark.png) | ![Seven days with their plans and interviews](docs/week.png) |
| **Insights into what you really finish** | **Habits, and how you felt** |
| ![Charts of finished plans, best weekdays and what goes together](docs/insights.png) | ![Thirty days of habits and moods as strips of colour](docs/habits.png) |

Also inside: tasks, job applications, goals, notes, courses, an evening review, and a search that jumps to the exact word. Switch off what you don't need, and make the rest yours: any colour you like, your own habits, ratings and questions.

## It stays yours

No account, no cloud, nobody reading over your shoulder. Your journal is a folder on your computer, and Beton tells you where when it starts. It never sends anything anywhere.

`Ctrl+C` stops Beton and `uvx beton@latest` updates it. Your journal stays as it is.

## Change it

You need [git](https://git-scm.com/downloads) and [just](https://just.systems/man/en/packages.html):

```sh
git clone https://github.com/Flacarel/beton.git
cd beton
just run
```

`just` lists the other commands.

[MIT](LICENSE) licence. The font is Inter Tight, under the SIL Open Font License.
