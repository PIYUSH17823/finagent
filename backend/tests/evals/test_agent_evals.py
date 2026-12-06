from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.services.ledger_service import verify_ledger_invariants


EVAL_CASES = [
    ("Got ₹50,000 salary", "allocate_income", "COMMITTED"),
    ("Spent ₹450 on petrol at IndianOil", "log_expense", "COMMITTED"),
    ("Paid ₹220 for lunch at Zomato", "log_expense", "COMMITTED"),
    ("Got ₹2,000 cash from Rahul for trip", "receive_cash", "COMMITTED"),
    ("Spent ₹300 cash on snacks from Rahul", "log_expense", "COMMITTED"),
    ("Where did Rahul's cash go?", "query_status", "INFO"),
    ("How much is left in my buckets?", "query_status", "INFO"),
    ("Where am I overspending?", "coaching_advice", "INFO"),
    ("Undo that mistake", "revert_expense", "REVERSED"),
]


def test_agent_golden_eval_suite_and_telemetry(
    client: TestClient, db_session: Session
):
    passed = 0
    for prompt, expected_intent, expected_status in EVAL_CASES:
        resp = client.post("/api/v1/agent/chat", json={"message": prompt})
        assert resp.status_code == 200
        body = resp.json()
        if (
            body["intent"] == expected_intent
            and body["action_status"] == expected_status
        ):
            passed += 1

    accuracy = passed / len(EVAL_CASES)
    assert accuracy == 1.0

    tel_resp = client.get("/api/v1/agent/telemetry")
    assert tel_resp.status_code == 200
    tel = tel_resp.json()
    assert tel["total_calls"] >= len(EVAL_CASES)
    assert tel["avg_latency_ms"] >= 0
    assert verify_ledger_invariants(db_session)
