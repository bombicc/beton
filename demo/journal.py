"""A made-up year for the demo: somebody who learns SQL, looks for a job and skips the gym."""

import json
import random
import shutil
from datetime import date, datetime, time, timedelta
from pathlib import Path

from sqlmodel import Session

from beton import tables
from beton.database import open_database

DAYS = 400
HABITS = {"Read": 0.8, "Exercise": 0.5, "Stretch": 0.6, "Early night": 0.4, "Write": 0.45}
SETTINGS = {
    "habits": list(HABITS),
    "disabled_modules": [],
    "start": False,
    "idle": 0,
}
BETTER_OR_WORSE = (0.2, 0.3, 1.3, 0.5, -0.1, -1.1, -1.3)  # than an average day, from Monday on
FREE_DAYS = [*range(150, 155), *range(228, 240)]  # ill, and on holiday
PHOTO_DAYS = (1, 2, 6, 9, 13, 17, 20, 31, 36, 45)

TODAY = [
    (time(9), time(10, 30), "Study SQL joins", True),
    (time(13), time(14), "Lunch with Ana", True),
    (time(18), None, "Gym", False),
]
COMING = [  # tomorrow, the day after, and so on
    [(time(9), time(10, 30), "Prepare interview answers"), (time(18), None, "Iron the shirt")],
    [(time(11), None, "Send two applications"), (time(13), time(14), "Groceries")],
    [(time(10), None, "Swim"), (time(20, 30), None, "Read 20 pages")],
    [(time(11), None, "Pancakes"), (time(18), None, "Dinner at mum's")],
    [(time(9), None, "Advanced SQL, chapter 4"), (time(16), None, "Plan the week")],
    [(time(9), time(10, 30), "Python exercises"), (time(13), None, "Dentist")],
]
# The times of a day, and what can happen then
PLANS = [
    (time(9), time(10, 30), ["Study SQL joins", "Python exercises", "Prepare interview answers"]),
    (time(11), None, ["Send two applications", "Fix the dashboard", "Practise with real data"]),
    (time(13), time(14), ["Lunch with Ana", "Groceries", "Post office", "Laundry"]),
    (time(15, 30), None, ["Walk by the river", "Call the landlord", "Coffee with a recruiter"]),
    (time(18), time(19), ["Gym", "Swim", "Cook something new", "Guitar practice"]),
    (time(20, 30), None, ["Call Radu", "Read 20 pages", "Film night", "Board games at Radu's"]),
]

# The last weeks, from yesterday backwards. None is a day without a word.
LATELY = [
    "Budget sheet finished. I spend more on coffee than on heating.",
    "Mum asked what a data analyst does. I explained it badly, then drew it. That worked.",
    "Pancakes, a long walk by the river, no laptop. I needed that.",
    None,
    "Good talk with the recruiter from Contoso. They want to see the dashboard project.",
    "Tried the new coffee place. Stayed for two hours and finished the whole chapter.",
    "Interview practice with Ana. I talk too fast when I'm nervous. Pause after each answer.",
    None,
    "The dashboard loads in a second now. It took four before.",
    "Got a rejection. It hurt less than the last one. Asked for feedback anyway.",
    "Up at six, two hours of study before breakfast. Mornings work for me.",
    "Burned the rice, saved the evening with pancakes.",
    "Rewrote the first page of my portfolio. Shorter is better.",
    None,
    "Called mum. We talked for an hour and planned the holidays.",
    "Two cover letters. The second one sounds like me, so I rewrote the first.",
    "Finished chapter three on the tram and missed my stop.",
    None,
    "Board games at Radu's. Phone in my bag all evening.",
    "Two applications before lunch. The rest of the day felt light.",
    "Slept eight hours and got more done than in the last two days together.",
]
EARLIER = [
    "Slow start, but the exercise worked after lunch. I should do the hard thing first.",
    "Two applications sent. The second one took an hour because of the form.",
    "Tired. Went for a walk by the river and felt better. It works every time.",
    "Finally understood window functions. I wrote my own example, and that helped.",
    "Ana got the job in Lisbon! We are planning a visit in spring.",
    "Too many small things today. Tomorrow only three, and the big one first.",
    "Studied in the library. No music, no phone, three good hours.",
    "Long call with mum. She found my old school reports.",
    "A quiet day. The good kind.",
    "Spent an hour on a chart, then removed it. The page got better.",
    "Learned a new song on the guitar. Slowly, but all of it.",
    "Phone interview. I knew more than I expected. Wrote down the two questions I missed.",
    "Rain all day. Read half a book and answered no messages.",
    "Fixed a mistake I had searched for since Monday. It was a comma.",
    "Swam a whole kilometre for the first time since summer.",
    "Asked for feedback and got some. It was useful.",
    "Mum's apple cake arrived by post, still in one piece.",
    "Cleaned the kitchen, then the desk. Easier to think now.",
    "Explained averages to Radu. You only know it once you can explain it.",
    "Nothing much today. Wrote it down anyway.",
    "Said no to something, and nobody was angry.",
    "Planned the week on paper with coffee. Less in my head, more in the calendar.",
    "Bad night, slow day. Did one thing and called it enough.",
    "The landlord came to look at the heating. New valve next week.",
    "Wrote a query that ran for eleven minutes. The next one took two seconds.",
    "Lost my keys, found them in the fridge. Early night.",
    "Radu won at chess again. He says it's not about winning.",
    "Read on the balcony until it got dark.",
    "Cleaned up a table with four spellings of the same city.",
    "Skipped the gym and felt bad about it for longer than the gym takes.",
    "Helped Ana move. My back knows about it.",
    "Finished a book. Started the next one ten minutes later.",
    "Drew the plan for the dashboard on a napkin. It is still the best version.",
    "Nobody wrote back today. Did my exercises anyway.",
    "Tried to cook without a recipe. Next time with a recipe.",
    "Talked to somebody who does the job I want. She started later than me.",
    "Turned off the news and got an evening back.",
    "The tram broke down, so I walked home and saw half the city.",
    "Practised the hard chord change until the neighbours knew it too.",
    "Deleted three apps. I already miss one of them.",
    "Asked a stupid question in the course. Five people had the same one.",
    "Bought flowers for the desk. It looks like somebody works there now.",
    "Two hours on a problem that a walk solved in ten minutes.",
    "Dinner with old friends. Nobody looked at a phone.",
]
ANSWERS = {
    "What went well?": [
        "Finished what I planned before dinner.",
        "Asked for help early.",
        "The phone stayed in the other room.",
        "Did the hard thing first.",
    ],
    "What was hard?": [
        "Starting. After ten minutes it was fine.",
        "Saying no.",
        "Stopping in time.",
    ],
    "What did you learn?": [
        "Two short sessions beat one long one.",
        "Sleep first, then plans.",
        "Ask what the numbers are for before drawing them.",
    ],
}
CHORES = ["Pay the rent", "Renew library card", "Return the parcel", "Back up my photos"]


def fill(folder: Path, photos: Path, theme: str = "system", view: str = "month") -> None:
    """Write the whole journal, so that its last page is today."""
    today, chance = date.today(), random.Random(7)
    (folder / "files").mkdir(parents=True)
    settings = SETTINGS | {"theme": theme, "view": view}
    (folder / "settings.json").write_text(json.dumps(settings))
    rows = [
        *past_days(today, chance),
        *today_and_soon(today),
        *tasks(today),
        *jobs(today),
        *learning(today),
        *goals(today),
        *notes(today),
    ]
    for number, days_ago in enumerate(PHOTO_DAYS):
        name = f"coffee{number}.jpg"
        shutil.copy(photos / f"{number}.jpg", folder / "files" / name)
        day = today - timedelta(days=days_ago)
        rows.append(tables.Attachment(day=day, name="Coffee.jpg", stored_as=name))
    with Session(open_database(folder)) as database:
        database.add_all(rows)
        database.commit()


def past_days(today: date, chance: random.Random):
    earlier, finished = EARLIER.copy(), {}
    for ago in range(DAYS, 0, -1):
        day = today - timedelta(days=ago)
        done = finished[ago] = how_much(ago, day, finished, chance)
        missed = chance.choice([0, 0, 1] if day.weekday() == 2 or not done else [0, 1, 1, 2])
        yield from plans(day, done, missed if ago > 1 else 0, chance)
        yield from feelings(day, chance)

        if ago <= len(LATELY):
            text = LATELY[ago - 1]
        elif chance.random() < 0.55:
            if ago % len(EARLIER) == 0:
                chance.shuffle(earlier)
            text = earlier[ago % len(EARLIER)]
        else:
            text = None
        if text:
            yield tables.JournalPage(day=day, text=text)
        if ago % 4 == 1:
            for question, answers in ANSWERS.items():
                answer = chance.choice(answers)
                yield tables.ReviewAnswer(day=day, question=question, text=answer)


def how_much(ago: int, day: date, finished: dict, chance: random.Random) -> int:
    """How many things got done. Neighbours in the calendar get different shades."""
    if ago in FREE_DAYS:
        return 0
    season = 0.5 if ago < 100 else -0.4 if 180 < ago < 260 else 0
    wanted = 2.7 + season + BETTER_OR_WORSE[day.weekday()] + chance.gauss(0, 1.1)
    neighbours = {finished.get(ago + 1), finished.get(ago + 7)}
    free = [number for number in range(6) if number not in neighbours]
    return min(free, key=lambda number: abs(number - wanted))


def plans(day: date, done: int, missed: int, chance: random.Random):
    slots = sorted(chance.sample(range(len(PLANS)), min(len(PLANS), done + missed)))
    finished = set(chance.sample(slots, done))
    for slot in slots:
        start, end, titles = PLANS[slot]
        title = chance.choice(titles)
        yield tables.PlanItem(day=day, start=start, end=end, title=title, done=slot in finished)


def feelings(day: date, chance: random.Random):
    """Mood follows sleep and exercise, so that Insights has something to find."""
    hours = chance.choice([5.5, 6, 6.5, 7, 7.5, 8, 8.5])
    habits = [habit for habit, often in HABITS.items() if chance.random() < often]
    mood = (
        hours
        - 4.5
        + 0.4 * ("Read" in habits)
        + (0.9 if "Exercise" in habits else -0.3)
        + chance.uniform(-0.6, 0.6)
    )
    mood = max(1, min(5, round(mood)))
    yield tables.Sleep(day=day, hours=hours)
    yield tables.Score(day=day, rating="Mood", score=mood)
    energy = max(1, min(5, mood + chance.choice([-1, 0, 0, 1])))
    yield tables.Score(day=day, rating="Energy", score=energy)
    for habit in habits:
        yield tables.HabitCheck(day=day, habit=habit)


def today_and_soon(today: date):
    for start, end, title, done in TODAY:
        yield tables.PlanItem(day=today, start=start, end=end, title=title, done=done)
    text = "The joins finally make sense. It took Ana, two coffees and the back of an envelope."
    yield tables.JournalPage(day=today, text=text)
    yield tables.Sleep(day=today, hours=8)
    yield tables.Score(day=today, rating="Mood", score=4)
    yield tables.Score(day=today, rating="Energy", score=4)
    for habit in ("Read", "Stretch"):
        yield tables.HabitCheck(day=today, habit=habit)
    for ahead, items in enumerate(COMING, 1):
        for start, end, title in items:
            day = today + timedelta(days=ahead)
            yield tables.PlanItem(day=day, start=start, end=end, title=title)


def tasks(today: date):
    for title, due in [
        ("Reply to the recruiter at Contoso", 0),
        ("Book train tickets home", 1),
        ("Finish chapter 4 of the SQL book", 2),
        ("Renew passport", 5),
        ("Put the dashboard into my CV", 6),
        ("Return Radu's drill", -3),
        ("Ask Ana to look at my portfolio", None),
        ("Compare prices for a webcam", None),
        ("Find a frame for the river photo", None),
    ]:
        yield tables.Task(title=title, due=None if due is None else today + timedelta(days=due))
    for number in range(44):
        done_on = today - timedelta(days=2 + number * 9)
        yield tables.Task(title=CHORES[number % len(CHORES)], done_on=done_on)


def jobs(today: date):
    order = ["Saved", "Applied", "Interview", "Offer"]
    for number, (company, role, stage, ago, notes) in enumerate(
        [
            ("Northwind", "Junior Data Analyst", "Interview", 18, "Ask who I would learn from."),
            (
                "Woodgrove",
                "Product Analyst",
                "Interview",
                15,
                "Three rounds. The next one is a task to take home.",
            ),
            (
                "Tailspin",
                "Analytics Engineer",
                "Offer",
                45,
                "Good team, clear answers. Reply before Friday.",
            ),
            ("Contoso", "BI Developer", "Applied", 9, "Asked about the dashboard project."),
            ("Fabrikam", "Data Analyst", "Applied", 4, "Ana knows somebody on the team."),
            ("Globex", "Python Developer", "Applied", 2, "Small team, remote first."),
            (
                "Wingtip",
                "Data Engineer",
                "Applied",
                0,
                "More engineering than analysis. Worth a try.",
            ),
            ("Litware", "SQL Developer", "Saved", 3, "Ten minutes by tram."),
            ("Proseware", "Data Analyst", "Saved", 2, "Ask about the salary first."),
            (
                "Fourth Coffee",
                "Reporting Analyst",
                "Saved",
                1,
                "Reports for forty shops. Interesting data.",
            ),
            (
                "Initech",
                "Reporting Analyst",
                "Rejected",
                40,
                "They wanted more experience with SQL.",
            ),
            (
                "Umbra Labs",
                "Data Analyst Trainee",
                "Rejected",
                33,
                "Friendly reply. Try again in summer.",
            ),
            ("Adatum", "Junior Analyst", "Rejected", 28, "No feedback."),
        ],
        1,
    ):
        applied_on = None if stage == "Saved" else today - timedelta(days=ago)
        follow_up = today + timedelta(days=number - 2) if stage == "Applied" else None
        meeting = today + timedelta(days=number * 7 - 5)
        while meeting.weekday() > 4 or (meeting.month, meeting.day) == (1, 1):
            meeting += timedelta(days=1)
        yield tables.Application(
            id=number,
            company=company,
            role=role,
            stage=stage,
            applied_on=applied_on,
            follow_up=follow_up,
            interview=datetime.combine(meeting, time(14, 30)) if stage == "Interview" else None,
            location=["Remote", "Bucharest", "Lisbon"][number % 3],
            notes=notes,
        )
        steps = ["Applied", stage] if stage == "Rejected" else order[: order.index(stage) + 1]
        for step, name in enumerate(steps):
            day = today - timedelta(days=max(0, ago - step * 6))
            yield tables.StageChange(application_id=number, stage=name, day=day)


def learning(today: date):
    for number, (topic, resources) in enumerate(
        {
            "Data": [
                ("SQL for beginners", 100, 300),
                ("Python course", 100, 190),
                ("Statistics, step by step", 100, 60),
                ("Dashboards that people read", 40, None),
                ("Advanced SQL", 65, None),
            ],
            "Guitar": [("First ten songs", 100, 120), ("Fingerstyle for beginners", 15, None)],
            "Writing": [("Clear and short", 80, None)],
        }.items(),
        1,
    ):
        yield tables.Topic(id=number, name=topic)
        for title, progress, ago in resources:
            finished_on = ago and today - timedelta(days=ago)
            yield tables.Resource(
                topic_id=number, title=title, progress=progress, finished_on=finished_on
            )


def goals(today: date):
    since = today - timedelta(days=DAYS)
    yield tables.Goal(measure="plan", period="month", target=80, since=since)
    yield tables.Goal(measure="applications", period="month", target=10, since=since)
    yield tables.Goal(measure="journal", period="month", target=20, since=since)
    yield tables.Goal(measure="resources", period="year", target=6, since=since)
    yield tables.Goal(measure="own", period="month", title="Publish my portfolio")
    yield tables.Goal(id=6, measure="own", period="year", title="Swim a whole kilometre")
    yield tables.GoalTick(goal_id=6, day=today)


def notes(today: date):
    for number, (title, text) in enumerate(
        [
            ("Lisbon in spring", "Fly on a Thursday. Stay near Graça, walk everywhere, "
             "book the tile museum. Ana knows a place for breakfast."),
            ("Interview answers", "Start with the dashboard and keep it under two minutes.\n"
             "Then what I would do differently today."),
            ("Questions for Tailspin", "How big is the team? Who would I learn from?\n"
             "What does a good first year look like?"),
            ("Good places to work", "Library: quiet, closes at eight.\n"
             "Corner café: great coffee, no sockets.\nStation: sockets, too loud."),
            ("Gift ideas", "Mum: the blue scarf from the market.\nAna: a good coffee grinder.\n"
             "Radu: a board game he doesn't know."),
            ("Books to read", "Deep Work. The Pragmatic Programmer. "
             "And the one Radu keeps talking about."),
            ("Mum's apple cake", "Four apples, three eggs, a cup of sugar.\n"
             "Flour: 'until it looks right'."),
            ("What helps on bad days", "A walk. One small task. Going to bed early.\n"
             "Not: reading job adverts at night."),
            ("Films to watch", "Perfect Days, Past Lives, and Spirited Away again."),
            ("Portfolio ideas", "A map of every bench in the city, sorted by sunlight."),
        ]
    ):  # fmt: skip
        changed = datetime.combine(today - timedelta(days=number * (number + 1)), time(10))
        yield tables.Note(title=title, text=text, changed=changed)
