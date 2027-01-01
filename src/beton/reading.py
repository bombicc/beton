"""Read what you type, such as "Dentist tomorrow 11:00", and write times the way you prefer."""

import re
from calendar import day_name, month_name
from contextlib import suppress
from datetime import date, datetime, time, timedelta

from beton.preferences import load_preferences
from beton.tables import PlanItem

CLOCK = r"((?:[01]?\d|2[0-3])[:.][0-5]\d(?:\s*[ap]m)?|(?:1[0-2]|0?[1-9])\s*[ap]m)"
TIMES = rf"{CLOCK}(?:\s*(?:[-–]|to)\s*{CLOCK})?"  # noqa: RUF001
TIME_FIRST = re.compile(rf"^(?:(?:(?:at|from)\s+)?{TIMES},?\s+)?(.+)$", re.IGNORECASE)
TIME_LAST = re.compile(rf"^(.+?),?\s+(?:(?:at|from)\s+)?({TIMES})$", re.IGNORECASE)
HOUR_LAST = re.compile(r"^(.+?),?\s+at\s+([01]?\d|2[0-3])[.!]*$", re.IGNORECASE)
SHARED_HALF = re.compile(
    r"\b(\d{1,2})([:.]\d\d)?(?=\s*(?:[-–]|to)\s*(\d{1,2})([:.]\d\d)?\s*([ap]m)\b)",  # noqa: RUF001
    re.IGNORECASE,
)

WEEKDAYS = [name.lower() for name in day_name]
MONTHS = [name.lower() for name in month_name]  # the first one is empty
MONTH = rf"(?:{'|'.join(f'{name[:3]}(?:{name[3:]})?' for name in MONTHS[1:])}|sept)\b"
NUMBER = r"\d\d?(?:st|nd|rd|th|\.)?"
DATE = rf"(?:(?:{'|'.join(f'{name}|{name[:3]}' for name in WEEKDAYS)}),?\s+)?(?:the\s+)?"
DATE += rf"(?:{NUMBER}\s+(?:of\s+)?{MONTH}\.?|{MONTH}\.?\s+{NUMBER}(?!\w))"
DATE += r"(?:,?\s+20\d\d\b(?![:.]\d))?"
DAY = r"(?P<which>on\s+|this\s+|next\s+)?"
DAY += rf"(?P<day>today|tomorrow|(?P<date>{DATE})|{'|'.join(WEEKDAYS)})"
DAY_FIRST = re.compile(
    rf"^(?P<before>(?:(?:at|from)\s+)?{TIMES},?\s+)?{DAY}(?P<comma>[,:])?\s+(?P<after>.+)$",
    re.IGNORECASE,
)
DAY_LAST = re.compile(
    rf"^(?P<before>.+?),?\s+{DAY}(?:\s+(?P<part>morning|afternoon|evening|night))?"
    rf"(?P<after>,?\s+(?:(?:(?:at|from)\s+)?{TIMES}|at\s+\d\d?))?[.!]*$",
    re.IGNORECASE,
)
ONLY_A_TIME = re.compile(rf"(?:at\s+)?(?:{TIMES}|\d\d?)", re.IGNORECASE)
# After one of these, the day is part of the words: "Slides for Monday", "Plan tomorrow"
NOT_WHEN = {"for", "until", "till", "by", "due", "before", "after", "since", "about", "than"}
NOT_WHEN |= {"every", "each", "from", "to", "of", "plan", "it's", "black", "good"}
NOT_WHEN |= {"on", "this", "next"}  # "next Monday" alone
TWO_DAYS = {"and", "or", "to", "&", "-", "–", *WEEKDAYS, "today", "tomorrow"}  # noqa: RUF001
# "Trip 9 January, 12 January" and "Gym 9, 12 January" are two days too,
# but "Dinner at 8, 9 January" isn't.
DATE_BEFORE = re.compile(rf"\b{DATE}$", re.IGNORECASE)
NUMBER_BEFORE = re.compile(r"(?<!\bat )\b\d\d?$", re.IGNORECASE)
# "9 January party" is about when, but "March 5 km", "10 may be enough"
# and "The 9 January issue" aren't.
UNCLEAR_DATE = re.compile(r"(?i:mar|may|the\b)|\d+ may")
# When "at 8" is in the evening and "at 6" in the morning. Otherwise 1 to 7 is after noon.
MORNING = {"morning", "breakfast", "wake", "alarm", "sunrise"}
EVENING = {"evening", "night", "tonight", "dinner", "party", "drinks", "film", "movie", "cinema"}
EVENING |= {"concert", "theatre", "theater", "pub", "bed", "sleep"}
DEADLINE = re.compile(r"\s+(?:due(?:\s+by)?|by)$", re.IGNORECASE)


def read_day(text: str, open_day: date, is_task: bool = False) -> tuple[str, date | None]:
    """Take the day out of "Dentist tomorrow 11:00", "Call mum on Friday" or "Party 9 January".

    For a task, "Send the report by Friday" is a day too.
    """
    text = write_both_halves(text.strip())
    if match := DAY_LAST.match(text):
        before = DEADLINE.sub("", match["before"]) if is_task else match["before"]
        if before.split()[-1].lower().rstrip(",") in NOT_WHEN | TWO_DAYS or DATE_BEFORE.search(
            before
        ):
            return text, None
        if match["date"] and NUMBER_BEFORE.search(before):
            return text, None
    elif match := DAY_FIRST.match(text):
        # "Monday blues" isn't about when, but "Monday, blues" and "Monday 20:00 blues" are.
        is_clear = match["before"] or match["which"] or match["comma"]
        is_clear = is_clear or match["day"].lower() in ("today", "tomorrow")
        is_clear = is_clear or (match["date"] and not UNCLEAR_DATE.match(match["date"]))
        is_clear = is_clear or TIME_FIRST.match(match["after"])[1]
        if not is_clear or match["after"].split()[0].lower() in TWO_DAYS:
            return text, None
        before = match["before"]
    else:
        return text, None
    day = find_date(match["date"]) if match["date"] else find_day(match, open_day)
    if not day:
        return text, None
    part = (match.groupdict().get("part") or "").lower()
    if match["after"] and not HOUR_LAST.match("-" + match["after"]):
        part = ""  # "tomorrow morning 7:00" doesn't need it, but "tomorrow morning at 7" does
    part = "at night" if part == "night" else part and f"in the {part}"
    words = [before, part, (match["after"] or "").lstrip(",")]
    words = " ".join(" ".join(filter(None, words)).split())
    if ONLY_A_TIME.fullmatch(words):
        return text, None
    return words, day


def find_day(match: re.Match, open_day: date) -> date:
    """The first day with this name, from the open day on. "Next Friday" is a week later."""
    name, which = match["day"].lower(), (match["which"] or "").strip().lower()
    if name in ("today", "tomorrow"):
        return date.today() + timedelta(days=name == "tomorrow")
    number = WEEKDAYS.index(name)
    if which == "next":
        return open_day + timedelta(days=7 - open_day.weekday() + number)
    return open_day + timedelta(days=(number - open_day.weekday()) % 7)


def find_date(text: str) -> date | None:
    """Read "9 January", "Jan 9th" or "9 January 2028". Without a year it is the next one."""
    number = int(re.search(r"\b\d\d?(?!\d)", text)[0])
    [name] = re.findall(MONTH, text, re.IGNORECASE)
    month = next(n for n, each in enumerate(MONTHS) if each and name.lower().startswith(each[:3]))
    year = re.search(r"20\d\d$", text)
    this_year = date.today().year
    for each in [int(year[0])] if year else range(this_year, this_year + 9):
        with suppress(ValueError):  # there is no 30 February
            day = date(each, month, number)
            if year or day >= date.today():
                return day
    return None


def write_day(day: date) -> str:
    """Write "today", "tomorrow" or "Friday, 8 January", and the year if it is another one."""
    near = {0: "today", 1: "tomorrow"}
    year = "" if day.year == date.today().year else f" {day.year}"
    return near.get((day - date.today()).days, f"{day:%A}, {day.day} {day:%B}{year}")


def read_plan(text: str, day: date) -> PlanItem | None:
    """Read text such as "Gym", "18:00 Gym", "6-7pm Gym", "18:00-19:30 Gym" or "Gym at 6"."""
    text = write_both_halves(text.strip())
    match = TIME_FIRST.match(text)
    if match and not match[1]:
        match = TIME_FIRST.match(TIME_LAST.sub(r"\2 \1", text))
    if not match:
        return None
    only_hour = None if match[1] else HOUR_LAST.match(text)
    if only_hour and (start := read_hour(only_hour[2], text)):
        return PlanItem(day=day, title=only_hour[1], start=start)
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


def read_hour(number: str, text: str) -> time | None:
    """Read the 7 of "Gym at 7", if it is clear which half of the day is meant."""
    hour, words = int(number), set(re.findall(r"\w+", text.lower()))
    if number.startswith("0") or hour > 12 or words & MORNING:
        return time(hour)
    if words & EVENING:
        return time(hour + 12) if 5 <= hour < 12 else None  # "Sleep at 12" is the next day
    return time(hour + 12 if hour <= 7 else hour)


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
