"""Job applications and the stages they go through."""

from dataclasses import dataclass
from datetime import date, datetime, timedelta

from sqlmodel import Session, select

from beton.tables import Application, StageChange

STAGES = ["Saved", "Applied", "Interview", "Offer", "Rejected"]


@dataclass(frozen=True)
class Event:
    """Something about an application that belongs to a day."""

    application: Application
    text: str


def move_to_stage(database: Session, application: Application, stage: str) -> None:
    """Change the stage and remember when. Moving back undoes the later stages."""
    application.stage = stage
    if stage == "Saved":
        application.applied_on = None
    elif application.applied_on is None:
        application.applied_on = date.today()
    database.add(application)
    database.flush()  # gives a new application its id

    reached = {change.stage: change for change in history(database, application)}
    for later in STAGES[STAGES.index(stage) + 1 :]:
        if later in reached:
            database.delete(reached[later])
    if stage not in reached:
        database.add(StageChange(application_id=application.id, stage=stage, day=date.today()))
    database.commit()


def applications_by_stage(database: Session) -> dict[str, list[Application]]:
    stages = {stage: [] for stage in STAGES}
    for application in database.exec(select(Application).order_by(Application.id.desc())):
        stages[application.stage].append(application)
    return stages


def history(database: Session, application: Application) -> list[StageChange]:
    changes = select(StageChange).where(StageChange.application_id == application.id)
    return database.exec(changes.order_by(StageChange.id)).all()


def events_on(database: Session, day: date) -> list[Event]:
    """Interviews and follow-ups that belong on a day's page."""
    midnight = datetime.combine(day, datetime.min.time())
    interviews = database.exec(
        select(Application)
        .where(Application.interview >= midnight)
        .where(Application.interview < midnight + timedelta(days=1))
        .order_by(Application.interview)
    )
    follow_ups = database.exec(select(Application).where(Application.follow_up == day))
    return [
        Event(job, f"{job.interview:%H:%M} Interview at {job.company}") for job in interviews
    ] + [Event(job, f"Follow up with {job.company}") for job in follow_ups]
