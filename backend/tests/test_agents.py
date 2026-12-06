from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.services.ledger_service import verify_ledger_invariants


def test_agent_status_endpoint(client: TestClient):
    resp = client.get("/api/v1/agent/status")
    assert resp.status_code == 200
    body = resp.json()
    assert body["effective_mode"] == "mock"
    assert body["voice_capable"] is True
    assert "IntakeAgent" in body["agents"]
    assert "VoiceIntakeAgent" in body["agents"]
    assert "record_expense" in body["tools"]


def test_voice_agent_endpoint_with_audio_upload(
    client: TestClient, db_session: Session
):
    client.post(
        "/api/v1/agent/chat",
        json={"message": "Got 10000 salary"},
    )
    resp = client.post(
        "/api/v1/agent/voice",
        files={"file": ("command.webm", b"RIFF-fake-webm-bytes", "audio/webm")},
        data={"fallback_transcript": "Spent 320 on petrol at HPCL"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["transcript"] == "Spent 320 on petrol at HPCL"
    assert body["action_status"] == "COMMITTED"
    assert body["ledger_changed"] is True
    assert body["tool_traces"][0]["agent_name"] == "VoiceIntakeAgent"
    assert body["tool_traces"][1]["arguments"]["merchant"] == "HPCL"
    assert verify_ledger_invariants(db_session)


def test_agent_natural_language_income_expense_and_hitl_flow(
    client: TestClient, db_session: Session
):
    # 1. Allocate salary via natural language
    alloc_resp = client.post(
        "/api/v1/agent/chat",
        json={"message": "Got 10000 salary"},
    )
    assert alloc_resp.status_code == 200
    alloc_data = alloc_resp.json()
    assert alloc_data["intent"] == "allocate_income"
    assert alloc_data["action_status"] == "COMMITTED"
    assert alloc_data["ledger_changed"] is True
    assert [t["agent_name"] for t in alloc_data["tool_traces"]] == [
        "IntakeAgent",
        "FinanceTools",
        "GuardAgent",
    ]

    # Fuel has 10% of 10,000 = 1,000. Spend 850 on petrol at IndianOil -> LOW warning
    exp_resp = client.post(
        "/api/v1/agent/chat",
        json={"message": "Spent 850 on petrol at IndianOil"},
    )
    assert exp_resp.status_code == 200
    exp_data = exp_resp.json()
    assert exp_data["intent"] == "log_expense"
    assert exp_data["action_status"] == "COMMITTED"
    assert len(exp_data["warnings"]) == 1
    assert exp_data["warnings"][0]["warning_level"] == "LOW"
    assert exp_data["tool_traces"][1]["arguments"]["merchant"] == "IndianOil"

    # Spend 500 more on fuel -> only 150 left -> NEEDS_FALLBACK HITL checkpoint
    ov_resp = client.post(
        "/api/v1/agent/chat",
        json={"message": "Paid 500 for fuel refill"},
    )
    assert ov_resp.status_code == 200
    ov_data = ov_resp.json()
    assert ov_data["action_status"] == "NEEDS_FALLBACK"
    assert ov_data["ledger_changed"] is False
    assert ov_data["pending_overflow"] is not None
    assert ov_data["pending_overflow"]["shortfall_rupees"] == 350.0

    # Resolve overflow naturally via chat
    res_resp = client.post(
        "/api/v1/agent/chat",
        json={
            "message": "Deduct from Normal Expense",
            "pending_overflow_id": ov_data["pending_overflow"]["pending_overflow_id"],
        },
    )
    assert res_resp.status_code == 200
    res_data = res_resp.json()
    assert res_data["intent"] == "resolve_overflow"
    assert res_data["action_status"] == "COMMITTED"
    assert res_data["ledger_changed"] is True

    # Query spending snapshot via chat
    snap_resp = client.post(
        "/api/v1/agent/chat",
        json={"message": "Show my daily spend snapshot"},
    )
    assert snap_resp.status_code == 200
    assert snap_resp.json()["intent"] == "query_status"
    assert "Today's spend" in snap_resp.json()["reply"]

    # Revert the last committed expense via natural language ("Undo that mistake")
    undo_resp = client.post(
        "/api/v1/agent/chat",
        json={"message": "Undo that mistake"},
    )
    assert undo_resp.status_code == 200
    undo_data = undo_resp.json()
    assert undo_data["intent"] == "revert_expense"
    assert undo_data["action_status"] == "REVERSED"
    assert undo_data["ledger_changed"] is True
    assert verify_ledger_invariants(db_session)
