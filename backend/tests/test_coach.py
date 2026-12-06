from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.ledger import Expense


def _bucket_map(client: TestClient) -> dict[str, dict]:
    resp = client.get("/api/v1/buckets")
    assert resp.status_code == 200
    return {b["slug"]: b for b in resp.json()}


def test_coach_detects_weekend_spike_merchant_leaks_and_memory(
    client: TestClient, db_session: Session
):
    buckets = _bucket_map(client)
    client.post(
        "/api/v1/income/allocate",
        json={
            "source": "Salary",
            "total_rupees": 20000,
            "allocations": [
                {"bucket_id": buckets["normal-expense"]["id"], "amount_rupees": 10000},
                {"bucket_id": buckets["fuel"]["id"], "amount_rupees": 5000},
                {"bucket_id": buckets["ring-for-gf"]["id"], "amount_rupees": 5000},
            ],
        },
    )

    # Log 3 recurring Zomato expenses (2 on a Saturday, 1 on a Wednesday)
    now = datetime.now(timezone.utc)
    # Find most recent Saturday and Wednesday within last 10 days
    days_since_sat = (now.weekday() - 5) % 7
    saturday = (now - timedelta(days=days_since_sat)).replace(hour=19, minute=0)
    if saturday > now:
        saturday -= timedelta(days=7)
    wednesday = saturday - timedelta(days=3)

    for desc, amt, mer, dt in [
        ("Swiggy Biryani", 600, "Swiggy", saturday),
        ("Swiggy Late Night", 800, "Swiggy", saturday),
        ("Weekday Tea", 100, "Chai Point", wednesday),
    ]:
        r = client.post(
            "/api/v1/expenses",
            json={
                "description": desc,
                "amount_rupees": amt,
                "bucket_id": buckets["normal-expense"]["id"],
                "merchant": mer,
            },
        )
        assert r.status_code == 201
        exp_id = r.json()["expense"]["id"]
        exp_row = db_session.get(Expense, exp_id)
        assert exp_row is not None
        exp_row.incurred_at = dt
        db_session.commit()

    insights_resp = client.get("/api/v1/insights?days=30")
    assert insights_resp.status_code == 200
    report = insights_resp.json()
    assert report["weekend_avg_rupees"] == 1400.0
    assert report["weekday_avg_rupees"] == 100.0
    assert report["weekend_spike_ratio"] == 14.0
    assert report["merchant_leaks"][0]["merchant_or_item"] == "Swiggy"
    assert report["merchant_leaks"][0]["tx_count"] == 2
    assert report["memory_count"] >= 3
    assert len(report["goal_paces"]) >= 1

    # Semantic memory search should surface Swiggy expenses
    mem_resp = client.get("/api/v1/insights/memory?q=Swiggy")
    assert mem_resp.status_code == 200
    matches = mem_resp.json()
    assert len(matches) >= 2
    assert any("Swiggy" in m["content"] for m in matches)

    # Ask JARVIS Coach via /agent/chat
    coach_resp = client.post(
        "/api/v1/agent/chat",
        json={"message": "Where am I overspending and how can I improve?"},
    )
    assert coach_resp.status_code == 200
    cbody = coach_resp.json()
    assert cbody["intent"] == "coaching_advice"
    assert "Weekend spending" in cbody["reply"] or "Swiggy" in cbody["reply"]
