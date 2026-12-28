# Beton

**Your day on one page. Your year on one wall.**

![The calendar next to the open day, with its plan, journal and habits](docs/today.png)

Every day is a square. Do nothing and it stays grey. Do a lot and it turns deep blue.

Beton is a planner and journal that lives on your own computer. No account, no cloud, nobody reading over your shoulder.

## Look around

| **Your year**, all at once | **Dark mode**, for night owls |
|---|---|
| ![Twelve months of days in shades of blue](docs/year.png) | ![The same day in dark mode](docs/today-dark.png) |
| **Your week**. Drag today's problems to Thursday | **Jobs**, from Saved to, hopefully, Offer |
| ![Seven days with their plans and interviews](docs/week.png) | ![Job applications in columns from Saved to Offer](docs/jobs.png) |
| **Insights** into what you really finish | **Habits**, and how you felt |
| ![Goals and charts of finished plans](docs/insights.png) | ![Thirty days of habits and moods as strips of colour](docs/habits.png) |
| **Photos**, month by month | **A start screen** for a calm morning |
| ![Pictures sorted by month](docs/photos.png) | ![A large clock over the blurred calendar](docs/start.png) |

There are also tasks, notes, courses and books, a short evening review, and a search that takes you to the exact word. Don't need something? Switch it off in Settings.

## Get it

**Mac:** with [Homebrew](https://brew.sh), paste this into Terminal:

```sh
brew install uv just
git clone https://github.com/Flacarel/beton.git
cd beton
just run
```

**Linux or Windows:** install [git](https://git-scm.com/downloads) and [uv](https://docs.astral.sh/uv/getting-started/installation/), then paste this:

```sh
git clone https://github.com/Flacarel/beton.git
cd beton
uv run beton
```

Your browser opens and your first day is waiting. Keep the terminal open while you use Beton.

With [just](https://just.systems) you get a few short commands:

| Command | What it does |
|---|---|
| `just run` | Starts Beton. `Ctrl+C` stops it |
| `git pull` | Gets the newest version |
| `just test` | Runs the tests |
| `just check` | Looks for mistakes and untidy code |
| `just format` | Tidies the code |

## Good to know

- Type `18:00 Call mum` or `6pm Gym` and it lands in your plan at the right time.
- Press `N` on any page to save a thought before it runs away.
- *Export* in Settings puts your whole journal in one zip, and *Import* brings it back.
- Everything stays in one folder:
  - Mac: `~/Library/Application Support/Beton`
  - Linux: `~/.local/share/Beton`
  - Windows: `%LOCALAPPDATA%\Beton\Beton`

## Licence

[MIT](LICENSE). The font is Inter Tight, under the SIL Open Font License.
