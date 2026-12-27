from datetime import date, timedelta

TODAY = date.today()


def add(client, **details):
    return client.post("/jobs", data={"company": "Northwind", "role": "Analyst"} | details)


def test_adding_and_moving_an_application(client):
    assert "Northwind" in add(client).text
    client.post("/jobs/1/stage", data={"stage": "Interview"})
    page = client.get("/jobs/1").text
    assert 'value="Interview" checked' in page
    assert page.index("<span>Applied</span>") < page.index("<span>Interview</span>")


def test_unknown_stages_are_rejected(client):
    add(client)
    assert client.post("/jobs/1/stage", data={"stage": "Hired"}).status_code == 422


def test_saved_applications_have_no_application_date_yet(client):
    add(client, stage="Saved")
    assert f'name="applied_on" value="{TODAY}"' not in client.get("/jobs/1").text
    client.post("/jobs/1/stage", data={"stage": "Applied"})
    assert f'name="applied_on" value="{TODAY}"' in client.get("/jobs/1").text


def test_details_are_saved_and_shown_on_their_day(client):
    add(client)
    tomorrow = TODAY + timedelta(days=1)
    details = {
        "company": "Northwind",
        "notes": "Ask about the team",
        "follow_up": str(TODAY),
        "interview": f"{tomorrow}T14:30",
    }
    assert client.put("/jobs/1", data=details).status_code == 204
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
