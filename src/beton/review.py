"""The steps of the evening review."""

from datetime import date, timedelta

from beton.preferences import load_preferences

TITLES = {
    "plan": "What did you do?",
    "habits": "How was it?",
    "questions": "Look back",
    "tomorrow": "What's next?",
}


def available_steps(day: date) -> list[str]:
    """Leave out what you switched off, what would be empty, and planning a day in the past."""
    preferences = load_preferences()
    skipped = {step for step in TITLES if not getattr(preferences, f"review_{step}")}
    is_empty = not (preferences.habits or preferences.ratings or preferences.sleep)
    if is_empty or "habits" in preferences.disabled_modules:
        skipped.add("habits")
    if day + timedelta(days=1) < date.today():
        skipped.add("tomorrow")
    if not preferences.questions:
        skipped.add("questions")
    return [step for step in TITLES if step not in skipped]
