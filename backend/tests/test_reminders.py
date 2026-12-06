from fastapi.testclient import TestClient
from sqlalchemy.orm import Session


def test_reminder_preferences_due_check_and_dismiss(
    client: TestClient, db_session: Session
):
    status_resp = client.get("/api/v1/reminders/status")
    assert status_resp.status_code == 200
    assert status_resp.json()["reminder_time_hhmm"] == "21:30"

    # Set reminder to 00:00 so it is guaranteed due_now today with 0 expenses logged
    put_resp = client.put(
        "/api/v1/reminders/preferences",
        json={"enabled": True, "reminder_time_hhmm": "00:00"},
    )
    assert put_resp.status_code == 200
    assert put_resp.json()["due_now"] is True

    # Dismiss marks today checked in -> due_now becomes False
    dis_resp = client.post("/api/v1/reminders/dismiss")
    assert dis_resp.status_code == 200
    assert dis_resp.json()["checked_in_today"] is True
    assert dis_resp.json()["due_now"] is False
