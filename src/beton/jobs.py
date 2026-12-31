"""Job applications and the stages they go through."""

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

from sqlmodel import Session, select

from beton.reading import write_clock
from beton.tables import Application, StageChange

STAGES = ["Saved", "Applied", "Interview", "Offer", "Rejected"]
CLOSED = ("Offer", "Rejected")


@dataclass(frozen=True)
class Event:
    """Something about an application that belongs to a day."""

    application: Application
    text: str


def move_to_stage(database: Session, application: Application, stage: str) -> None:
    """Change the stage and remember when.

    Moving back hides the later stages but keeps their dates, in case the move was a mistake.
    Going back to a known stage forgets what was only tried today.
    """
    today = date.today()
    application.stage = stage
    if stage == "Saved" and application.applied_on == today:
        application.applied_on = None
    elif stage != "Saved" and application.applied_on is None:
        application.applied_on = today
    database.add(application)
    database.flush()  # gives a new application its id

    changes = {change.stage: change for change in all_changes(database, application)}
    reached_before = changes.get(stage)
    for change in changes.values():
        undone = is_later(change.stage, stage) or (reached_before and change.id > reached_before.id)
        if undone and change.day == today:
            database.delete(change)
    if not reached_before:
        day = application.applied_on if stage == "Applied" else today
        database.add(StageChange(application_id=application.id, stage=stage, day=day))
    database.commit()


def is_later(stage: str, other: str) -> bool:
    return STAGES.index(stage) > STAGES.index(other)


def applications_by_stage(database: Session) -> dict[str, list[Application]]:
    """What comes next is at the top of its stage, then the newest."""
    stages = {stage: [] for stage in STAGES}
    for application in database.exec(select(Application).order_by(Application.id.desc())):
        stages[application.stage].append(application)
    for stage in STAGES:
        if stage not in CLOSED:
            stages[stage].sort(key=next_date)
    return stages


def next_date(application: Application) -> date:
    """The day of the interview or the follow-up, whichever comes first."""
    dates = [application.follow_up] if application.follow_up else []
    if application.interview and application.interview.date() >= date.today():
        dates.append(application.interview.date())
    return min(dates, default=date.max)


def summarise(stages: dict[str, list[Application]]) -> tuple[int, str]:
    """How many applications wait for an answer, for the top of the page."""
    count = len(stages["Applied"]) + len(stages["Interview"])
    return count, "in progress" if count else "Nothing in progress"


def all_changes(database: Session, application: Application) -> list[StageChange]:
    changes = select(StageChange).where(StageChange.application_id == application.id)
    return database.exec(changes.order_by(StageChange.id)).all()


def history(database: Session, application: Application) -> list[StageChange]:
    """The stages up to the current one."""
    changes = all_changes(database, application)
    return [change for change in changes if not is_later(change.stage, application.stage)]


def events_on(database: Session, day: date) -> list[Event]:
    """Interviews and follow-ups that belong on a day's page."""
    midnight = datetime.combine(day, time.min)
    today = date.today()
    still_open = Application.stage.not_in(CLOSED)

    interviews = select(Application).where(
        Application.interview >= midnight, Application.interview < midnight + timedelta(days=1)
    )
    if day >= today:
        interviews = interviews.where(still_open)

    follow_ups = select(Application).where(still_open, Application.follow_up == day)
    if day == today:  # late ones stay until they are done
        follow_ups = select(Application).where(still_open, Application.follow_up <= day)

    return [
        Event(job, f"{write_clock(job.interview)} Interview at {job.company}")
        for job in database.exec(interviews.order_by(Application.interview))
    ] + [
        Event(job, f"Follow up with {job.company}" + (", late" if job.follow_up < day else ""))
        for job in database.exec(follow_ups.order_by(Application.follow_up))
    ]
