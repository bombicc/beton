"""Read what you type, such as "Dentist tomorrow 11:00", and write times the way you prefer."""

import re
from calendar import day_name
from datetime import date, datetime, time, timedelta

from beton.preferences import load_preferences
from beton.tables import PlanItem

CLOCK = r"((?:[01]?\d|2[0-3])[:.][0-5]\d(?:\s*[ap]m)?|(?:1[0-2]|0?[1-9])\s*[ap]m)"
TIMES = rf"{CLOCK}(?:\s*(?:[-–]|to)\s*{CLOCK})?"  # noqa: RUF001
TIME_FIRST = re.compile(rf"^(?:(?:at\s+)?{TIMES},?\s+)?(.+)$", re.IGNORECASE)
TIME_LAST = re.compile(rf"^(.+?),?\s+(?:at\s+)?({TIMES})$", re.IGNORECASE)
SHARED_HALF = re.compile(
    r"\b(\d{1,2})([:.]\d\d)?(?=\s*(?:[-–]|to)\s*(\d{1,2})([:.]\d\d)?\s*([ap]m)\b)",  # noqa: RUF001
    re.IGNORECASE,
)

WEEKDAYS = [name.lower() for name in day_name]
DAY = rf"(?P<which>on\s+|this\s+|next\s+)?(?P<day>today|tomorrow|{'|'.join(WEEKDAYS)})"
DAY_FIRST = re.compile(
    rf"^(?P<before>(?:at\s+)?{TIMES},?\s+)?{DAY}(?P<comma>[,:])?\s+(?P<after>.+)$", re.IGNORECASE
)
DAY_LAST = re.compile(
    rf"^(?P<before>.+?),?\s+{DAY}(?:\s+(?P<part>morning|afternoon|evening|night))?"
    rf"(?P<after>,?\s+(?:(?:at\s+)?{TIMES}|at\s+\d\d?))?[.!]*$",
    re.IGNORECASE,
)
ONLY_A_TIME = re.compile(rf"(?:at\s+)?(?:{TIMES}|\d\d?)", re.IGNORECASE)
# After one of these, the day is part of the words: "Slides for Monday", "Plan tomorrow"
NOT_WHEN = {"for", "until", "till", "by", "due", "before", "after", "since", "about", "than"}
NOT_WHEN |= {"every", "each", "from", "to", "of", "plan", "it's", "black", "good"}
NOT_WHEN |= {"on", "this", "next"}  # "next Monday" alone
TWO_DAYS = {"and", "or", "&", "-", "–", *WEEKDAYS, "today", "tomorrow"}  # noqa: RUF001
DEADLINE = re.compile(r"\s+(?:due(?:\s+by)?|by)$", re.IGNORECASE)


def read_day(text: str, open_day: date, is_task: bool = False) -> tuple[str, date | None]:
    """Take the day out of "Dentist tomorrow 11:00", "Call mum on Friday" or "Friday 9:00 Gym".

    For a task, "Send the report by Friday" is a day too.
    """
    text = write_both_halves(text.strip())
    if match := DAY_LAST.match(text):
        before = DEADLINE.sub("", match["before"]) if is_task else match["before"]
        if before.split()[-1].lower().rstrip(",") in NOT_WHEN | TWO_DAYS:
            return text, None
    elif match := DAY_FIRST.match(text):
        # "Monday blues" isn't about when, but "Monday, blues" and "Monday 20:00 blues" are.
        is_clear = match["before"] or match["which"] or match["comma"]
        is_clear = is_clear or match["day"].lower() in ("today", "tomorrow")
        is_clear = is_clear or TIME_FIRST.match(match["after"])[1]
        if not is_clear or match["after"].split()[0].lower() in TWO_DAYS:
            return text, None
        before = match["before"]
    else:
        return text, None
    part = (match.groupdict().get("part") or "").lower() if not match["after"] else ""
    part = "at night" if part == "night" else part and f"in the {part}"
    words = [before, part, (match["after"] or "").lstrip(",")]
    words = " ".join(" ".join(filter(None, words)).split())
    if ONLY_A_TIME.fullmatch(words):
        return text, None
    return words, find_day(match["day"].lower(), (match["which"] or "").strip().lower(), open_day)


def find_day(name: str, which: str, open_day: date) -> date:
    """The first day with this name, from the open day on. "Next Friday" is a week later."""
    if name in ("today", "tomorrow"):
        return date.today() + timedelta(days=name == "tomorrow")
    number = WEEKDAYS.index(name)
    if which == "next":
        return open_day + timedelta(days=7 - open_day.weekday() + number)
    return open_day + timedelta(days=(number - open_day.weekday()) % 7)


def write_day(day: date) -> str:
    """Write "today", "tomorrow" or "Friday, 8 January"."""
    near = {0: "today", 1: "tomorrow"}
    return near.get((day - date.today()).days, f"{day:%A}, {day.day} {day:%B}")


def read_plan(text: str, day: date) -> PlanItem | None:
    """Read text such as "Gym", "18:00 Gym", "6-7pm Gym", "18:00-19:30 Gym" or "Gym at 6pm"."""
    text = write_both_halves(text.strip())
    match = TIME_FIRST.match(text)
    if match and not match[1]:
        match = TIME_FIRST.match(TIME_LAST.sub(r"\2 \1", text))
    if not match:
        return None
    start, end, title = match.groups()
    return PlanItem(
        day=day,
        title=title,
        start=read_clock(start) if start else None,
        end=read_clock(end) if end else None,
    )


def write_both_halves(text: str) -> str:
    """Turn "6-7pm" into "6pm-7pm"."""

    def add_half(match: re.Match) -> str:
        first, second = (int(match[1]), match[2] or ""), (int(match[3]), match[4] or "")
        return match[0] + match[5] if first < second else match[0]

    return SHARED_HALF.sub(add_half, text, count=1)


def read_clock(text: str) -> time:
    """Read "18:00", "6pm" or "6:30 pm"."""
    hour, minute, *_ = [int(number) for number in re.findall(r"\d+", text)] + [0]
    if text.lower().endswith("am"):
        hour %= 12
    elif text.lower().endswith("pm"):
        hour = hour % 12 + 12
    return time(hour, minute)


def write_clock(moment: time | datetime) -> str:
    """Write "18:00", or "6pm" if you prefer that. Both can be read again."""
    if load_preferences().clock == "24":
        return f"{moment:%H:%M}"
    half = "pm" if moment.hour >= 12 else "am"
    return f"{moment.hour % 12 or 12}{f':{moment:%M}' if moment.minute else ''}{half}"
