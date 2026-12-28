# Beton

**Your day on one page. Your year on one wall.**

![The calendar next to the open day, with its plan, journal, habits and ratings](docs/today.png)

I had one app for my plans, another for my journal, another for my habits, and my job applications somewhere else entirely. So I made one place for all of it.

Every day is a square. Do nothing and it stays grey. Do a lot and it turns deep blue. After a few weeks, one look tells you how life has been going.

Beton lives on your Mac. No account, no cloud, nobody reading over your shoulder.

| **Light or dark**, with one click | **Jobs**, from Saved to Offer |
|---|---|
| ![The same day in dark mode](docs/today-dark.png) | ![Job applications in columns from Saved to Offer](docs/jobs.png) |
| **Insights** into what you finish | **Habits** and how you felt |
| ![Goals and charts of finished plans](docs/insights.png) | ![Thirty days of habits and moods as strips of colour](docs/habits.png) |
| **Your week**, one row a day | **Notes** for everything without a date |
| ![Seven days with their plans next to the open day](docs/week.png) | ![A list of notes with their first lines](docs/notes.png) |

## A day with Beton

![The start screen: a large clock over the blurred calendar](docs/start.png)

**Morning.** Your day starts with a big clock over your blurred calendar. Press any key and everything comes into focus. Type `18:00 Call mum` or `6pm Gym`, press Enter, and it's in your plan. Gym every Monday? Say so once and it comes back by itself. Whatever you didn't get to yesterday is one click away.

**During the day.** Tick things off. Something pops into your head? Press `N` on any page, type it, and it's saved before you forget it. Write a few lines, add a photo. Press *Focus* and everything except your words disappears. Leaving your desk? Press *Sleep* to cover the page, or let Beton do it after a few quiet minutes. You choose how many in Settings.

**Evening.** Four small steps: what you did, how it felt, your own questions, and a plan for tomorrow. Then close the laptop.

## And the bigger things

- **Week:** all seven days with their plans. Not going to happen today? Drag it to Thursday.
- **Jobs:** drag an application from Saved to, hopefully, Offer. Interviews and follow-ups turn up in your day by themselves.
- **Learning:** every course, book and link you meant to finish, with an honest bar showing how far you really got.
- **Tasks:** for everything that isn't today's problem yet. When it is, one click puts it in your plan.
- **Notes:** gift ideas, interview answers, that recipe. They save while you type.
- **Photos:** every picture you added, month by month. Click one to go back to its day.
- **Habits:** one click a day, and a streak you won't want to break.
- **Insights:** which weekday do you actually stick to your plan? Are the days after a good night better? Your own days have the answer.
- **Search:** find that thing you wrote in March.

## Make it yours

Don't need something? Flip its switch and it's gone from the menu. Pick a colour, write your own habits and evening questions, choose when Beton goes to sleep. New here? Switch on *Examples*, and pages you haven't used yet faintly show what could be there.

![Settings: switches for every module, and buttons to pick the theme and colour](docs/settings.png)

## Set it up

Open Terminal and paste this, line by line. It needs [Homebrew](https://brew.sh):

```sh
brew install uv just
git clone https://github.com/Flacarel/beton.git
cd beton
just run
```

That's it. Your browser opens, you pick what you need, and your first day is waiting. Leave Terminal open while you use Beton.

Next time, type `cd beton` and then `just run`. For a newer version, type `git pull` first.

| Command | What it does |
|---|---|
| `just run` | Starts Beton. `Ctrl+C` stops it |
| `just test` | Runs the tests |
| `just check` | Looks for mistakes and untidy code |
| `just format` | Tidies the code |

## Your data

It all sits in one folder, `~/Library/Application Support/Beton`. Beton backs up your writing every day you start it and keeps the last 14 copies. The copy you can put back yourself is the one from *Export* in Settings: everything in one zip, with your photos and files. Press it now and then.

New Mac? Press *Import* in Settings and pick that zip. Import replaces what's in Beton, so it first puts a copy of that aside.

## Licence

[MIT](LICENSE). The font is Inter Tight, under the SIL Open Font License.
