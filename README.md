# Beton

**One private place for your days: what you plan, what you did and how it went.**

![The calendar next to the open day, with its plan, journal, habits and ratings](docs/today.png)

I made Beton because my plans, journal, habits, courses and job applications were spread over different apps. Here they share one calendar. Each day has its own page, and the more you did, the stronger its colour.

It runs on your own computer and opens in your browser. There is no account, and nothing you write leaves your machine.

| **Light or dark**, with one click | **Jobs**, from Saved to Offer |
|---|---|
| ![The same day in dark mode](docs/today-dark.png) | ![Job applications in columns from Saved to Offer](docs/jobs.png) |
| **Insights** into what you finish | **Habits** and how you felt |
| ![Goals and charts of finished plans](docs/insights.png) | ![Thirty days of habits and moods as strips of colour](docs/habits.png) |

## What it does

- **Calendar:** a month or a whole year at a glance.
- **Plan:** type `18:00 Call mum`, `6pm Gym` or `09:00-11:00 Study` and press Enter. Tick it off when it's done. What you didn't finish is offered again the next day.
- **Journal:** one page per day with photos and files, saved while you type. *Focus* hides everything else.
- **Habits:** your own list, one click each, with streaks. Rate your mood, energy and sleep next to it.
- **Evening review:** four short steps to close the day, with your own questions.
- **Tasks:** a list with due dates. Put a task into a day with one click.
- **Jobs:** a board of your applications. Interviews and follow-ups show up on their day.
- **Learning:** topics with their courses, books and links, and how far you are in each.
- **Insights:** goals that fill in by themselves, and charts of what you finish, your applications and how you feel.
- **Search and export:** find anything you wrote, or download all of it in one zip.
- **Yours to change:** switch off what you don't need, and choose your habits, evening questions, colour, and light or dark.

## Run it

Beton is made for the Mac. You need [git](https://git-scm.com) and [uv](https://docs.astral.sh/uv/getting-started/installation/), which installs everything else.

```sh
git clone https://github.com/Flacarel/beton.git
cd beton
uv run beton
```

The app opens at `http://127.0.0.1:4747` and only answers your own computer. Press `Ctrl+C` to stop it.

## Your data

Everything stays in one folder: `~/Library/Application Support/Beton`. Set `BETON_DATA_DIR` to use a different one.

Beton copies your journal once a day, when it starts, and keeps the last 14 copies in the `backups` folder. Photos and files are kept in `files` and are not part of those copies, so export now and then or include the folder in your own backup.

## What comes next

The [plan](PLAN.md) lists what is done and what is still to come.

## Licence

[MIT](LICENSE). The bundled font, Inter Tight, uses the SIL Open Font License.
