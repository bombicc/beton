from datetime import date, timedelta

import pytest
from sqlmodel import Session, select

from beton.database import open_database
from beton.jobs import history
from beton.preferences import data_dir
from beton.tables import Application, StageChange

TODAY = date.today()


def add(client, **details):
    return client.post("/jobs", data={"company": "Northwind", "role": "Analyst"} | details)


def test_adding_and_moving_an_application(client):
    assert "Northwind" in add(client).text
    client.post("/jobs/1/stage", data={"stage": "Interview"})
    page = client.get("/jobs/1").text
    assert 'value="Interview" aria-pressed="true"' in page
    assert page.index("<span>Applied</span>") < page.index("<span>Interview</span>")


def test_unknown_stages_are_rejected(client):
    add(client)
    assert client.post("/jobs/1/stage", data={"stage": "Hired"}).status_code == 422


def test_saved_applications_have_no_application_date_yet(client):
    add(client, stage="Saved")
    assert f'value="{TODAY}"' not in client.get("/jobs/1").text
    client.post("/jobs/1/stage", data={"stage": "Applied"})
    assert f'value="{TODAY}"' in client.get("/jobs/1").text


def test_details_are_saved_and_shown_on_their_day(client):
    add(client)
    tomorrow = TODAY + timedelta(days=1)
    details = {
        "company": "Northwind",
        "notes": "Ask about the team",
        "follow_up": str(TODAY),
        "interview": f"{tomorrow}T14:30",
    }
    assert client.put("/jobs/1", data=details).status_code == 200
    assert "Ask about the team" in client.get("/jobs/1").text
    assert "Follow up with Northwind" in client.get("/").text
    assert "14:30 Interview at Northwind" in client.get(f"/day/{tomorrow}").text

    client.put("/jobs/1", data={"company": "Northwind", "follow_up": "", "interview": ""})
    assert "Follow up with Northwind" not in client.get("/").text


def test_an_application_keeps_its_company_name(client):
    add(client)
    client.put("/jobs/1", data={"company": " ", "notes": "Kept"})
    page = client.get("/jobs/1").text
    assert "Northwind" in page
    assert "Kept" in page


def test_only_web_links_can_be_opened(client):
    add(client)
    client.put("/jobs/1", data={"company": "Northwind", "link": "javascript:alert(1)"})
    assert "Open the listing" not in client.get("/jobs/1").text


def test_removing_an_application(client):
    add(client)
    assert client.delete("/jobs/1").headers["hx-redirect"] == "/jobs"
    assert client.get("/jobs/1").status_code == 404


@pytest.fixture
def interview_last_week(client):
    """An application from two weeks ago that got an interview last week."""
    add(client)
    client.post("/jobs/1/stage", data={"stage": "Interview"})
    with Session(open_database(data_dir())) as database:
        applied, interview = database.exec(select(StageChange).order_by(StageChange.id)).all()
        job = database.get(Application, 1)
        applied.day = job.applied_on = TODAY - timedelta(days=14)
        interview.day = TODAY - timedelta(days=7)
        database.add_all([applied, interview, job])
        database.commit()


def stage_days(client):
    with Session(open_database(data_dir())) as database:
        job = database.get(Application, 1)
        return job.applied_on, {change.stage: change.day for change in history(database, job)}


def test_a_wrong_move_and_back_keeps_the_real_dates(client, interview_last_week):
    before = stage_days(client)
    for stage in ("Saved", "Interview"):
        client.post("/jobs/1/stage", data={"stage": stage})
    assert stage_days(client) == before


def test_a_wrong_move_forward_is_forgotten(client, interview_last_week):
    for stage in ("Offer", "Interview", "Rejected"):
        client.post("/jobs/1/stage", data={"stage": stage})
    assert set(stage_days(client)[1]) == {"Applied", "Interview", "Rejected"}


def test_late_follow_ups_stay_on_today_until_the_job_is_closed(client):
    add(client)
    yesterday = str(TODAY - timedelta(days=1))
    client.put("/jobs/1", data={"company": "Northwind", "follow_up": yesterday})
    assert "Follow up with Northwind, late" in client.get("/").text
    client.post("/jobs/1/stage", data={"stage": "Rejected"})
    assert "Follow up" not in client.get("/").text


def test_links_without_https_are_completed(client):
    add(client)
    saved = client.put("/jobs/1", data={"company": "Northwind", "link": "www.example.com/jobs"})
    assert 'href="https://www.example.com/jobs"' in saved.text


def test_the_summary_counts_open_applications(client):
    assert "Nothing in progress</h1>" in client.get("/jobs").text
    assert "<b>1</b> in progress</h1>" in add(client).text
    assert "Nothing in progress</h1>" in client.post("/jobs/1/stage", data={"stage": "Offer"}).text


def test_the_history_follows_the_application_date(client):
    add(client, company="Contoso")
    client.put("/jobs/1", data={"company": "Contoso", "applied_on": "2020-03-05"})
    assert "<span>Applied</span> <time>5 Mar 2020</time>" in client.get("/jobs/1").text


def test_older_rejections_are_folded_away(client):
    for _ in range(10):
        add(client, company="Contoso", stage="Rejected")
    page = client.get("/jobs").text
    assert "2 older" in page
    assert page.count("<strong>Contoso</strong>") == 10
