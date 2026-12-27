# Beton

A private daily journal that runs on your own computer. Plan your day, record what you did, write about it, and see the patterns.

## What it does

- **Calendar:** a month or a whole year at a glance. The more you did, the stronger the colour.
- **Plan:** type `18:00 Call mum`, `6pm Gym` or `09:00-11:00 Study` and press Enter. Tick it off when it's done. What you didn't finish is offered again the next day.
- **Journal:** one page per day with photos and files, saved while you type. *Focus* hides everything else.
- **Habits:** your own list, one click each, with streaks. Rate your mood, energy and sleep next to it.
- **Evening review:** four short steps to close the day, with your own questions.
- **Tasks:** a list with due dates. Put a task into a day with one click.
- **Jobs:** a board of your applications. Interviews and follow-ups show up on their day.
- **Learning:** topics with their courses, books and links, and how far you are in each.
- **Insights:** goals that fill in by themselves, and charts of what you finish, your applications and how you feel.
- **Search and export:** find anything you wrote, or download all of it in one zip.
- **Yours to change:** features, colour, light or dark, and the amount of animation.

See the [plan](PLAN.md) for what comes next.

## Run it

You need [uv](https://docs.astral.sh/uv/).

```sh
uv run beton
```

The app opens at `http://127.0.0.1:4747`. It only answers requests from your own computer.

## Your data

Everything stays in one folder on your computer. On a Mac that is `~/Library/Application Support/Beton`. Set `BETON_DATA_DIR` to use a different one.

Beton copies your journal once a day, when it starts, and keeps the last 14 copies in the `backups` folder. Photos and files are kept in `files` and are not part of those copies, so export now and then or include the folder in your own backup.

## Develop

```sh
uv run pytest
uv run ruff check
uv run ruff format
```

Python and FastAPI serve the pages, SQLite stores the journal, [htmx](https://htmx.org) updates parts of a page, and the rest is plain CSS with a little JavaScript. There is no build step. All colours, fonts and animation timings are in [`tokens.css`](src/beton/static/css/tokens.css).

## Licence

[MIT](LICENSE). The bundled font, Inter Tight, uses the SIL Open Font License.
