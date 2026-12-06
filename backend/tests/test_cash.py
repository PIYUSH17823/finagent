from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.services.ledger_service import verify_ledger_invariants


def _bucket_map(client: TestClient) -> dict[str, dict]:
    resp = client.get("/api/v1/buckets")
    assert resp.status_code == 200
    return {b["slug"]: b for b in resp.json()}


def test_cash_lots_fifo_named_source_trace_and_revert(
    client: TestClient, db_session: Session
):
    buckets = _bucket_map(client)
    # Allocate 5000 to Fuel to confirm cash expenses NEVER touch salary buckets
    client.post(
        "/api/v1/income/allocate",
        json={
            "source": "Salary",
            "total_rupees": 5000,
            "allocations": [
                {"bucket_id": buckets["fuel"]["id"], "amount_rupees": 5000}
            ],
        },
    )

    # Receive two physical cash lots: Rahul (500) then Dad (1000)
    r1 = client.post(
        "/api/v1/cash/receive",
        json={"source": "Rahul", "amount_rupees": 500, "purpose": "Dinner split"},
    )
    assert r1.status_code == 201
    r2 = client.post(
        "/api/v1/cash/receive",
        json={"source": "Dad", "amount_rupees": 1000, "purpose": "Bike service"},
    )
    assert r2.status_code == 201

    # Spend 700 in cash via FIFO -> drains all 500 from Rahul + 200 from Dad
    # Category tagged as Fuel, but Fuel salary bucket remains 5000!
    cash_exp = client.post(
        "/api/v1/expenses",
        json={
            "description": "Cash Petrol + Air",
            "amount_rupees": 700,
            "bucket_id": buckets["fuel"]["id"],
            "payment_mode": "cash",
        },
    )
    assert cash_exp.status_code == 201
    exp_body = cash_exp.json()
    assert exp_body["expense"]["payment_mode"] == "cash"

    after_buckets = _bucket_map(client)
    assert after_buckets["fuel"]["balance_rupees"] == 5000.0

    lots = {l["source"]: l for l in client.get("/api/v1/cash/lots").json()}
    assert lots["Rahul"]["remaining_rupees"] == 0.0
    assert lots["Dad"]["remaining_rupees"] == 800.0
    assert len(lots["Rahul"]["usages"]) == 1
    assert lots["Rahul"]["usages"][0]["category_name"] == "Fuel"

    # Revert the cash expense -> restores 500 to Rahul and 200 to Dad
    rev = client.post(f"/api/v1/expenses/{exp_body['expense']['id']}/revert")
    assert rev.status_code == 200
    lots_after_rev = {l["source"]: l for l in client.get("/api/v1/cash/lots").json()}
    assert lots_after_rev["Rahul"]["remaining_rupees"] == 500.0
    assert lots_after_rev["Dad"]["remaining_rupees"] == 1000.0
    assert verify_ledger_invariants(db_session)


def test_jarvis_voice_cash_commands_and_trace(
    client: TestClient, db_session: Session
):
    c1 = client.post(
        "/api/v1/agent/chat",
        json={"message": "Got 2000 cash from Rahul for trip"},
    )
    assert c1.status_code == 200
    assert c1.json()["intent"] == "receive_cash"
    assert c1.json()["action_status"] == "COMMITTED"

    c2 = client.post(
        "/api/v1/agent/chat",
        json={"message": "Spent 350 cash on snacks from Rahul"},
    )
    assert c2.status_code == 200
    assert c2.json()["action_status"] == "COMMITTED"
    assert "salary buckets unchanged" in c2.json()["reply"].lower()

    c3 = client.post(
        "/api/v1/agent/chat",
        json={"message": "Where did Rahul's cash go?"},
    )
    assert c3.status_code == 200
    assert "1,650" in c3.json()["reply"]
    assert "Snacks" in c3.json()["reply"]
    assert verify_ledger_invariants(db_session)
