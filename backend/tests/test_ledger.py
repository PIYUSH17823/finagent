from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.services.ledger_service import verify_ledger_invariants


def _bucket_map(client: TestClient) -> dict[str, dict]:
    resp = client.get("/api/v1/buckets")
    assert resp.status_code == 200
    return {b["slug"]: b for b in resp.json()}


def test_seed_buckets_and_goal_setup(client: TestClient):
    buckets = _bucket_map(client)
    assert set(buckets.keys()) == {
        "parents",
        "normal-expense",
        "fuel",
        "savings",
        "mutual-funds",
        "ring-for-gf",
    }
    assert buckets["ring-for-gf"]["goal_target_rupees"] == 100000.0
    assert buckets["parents"]["is_protected"] is True
    assert buckets["fuel"]["is_protected"] is False


def test_income_allocation_and_exact_sum_validation(
    client: TestClient, db_session: Session
):
    buckets = _bucket_map(client)

    bad_resp = client.post(
        "/api/v1/income/allocate",
        json={
            "source": "Monthly Salary",
            "total_rupees": 50000,
            "allocations": [
                {"bucket_id": buckets["parents"]["id"], "amount_rupees": 10000},
                {"bucket_id": buckets["fuel"]["id"], "amount_rupees": 5000},
            ],
        },
    )
    assert bad_resp.status_code == 400

    good_resp = client.post(
        "/api/v1/income/allocate",
        json={
            "source": "Monthly Salary",
            "total_rupees": 50000,
            "allocations": [
                {"bucket_id": buckets["parents"]["id"], "amount_rupees": 10000},
                {"bucket_id": buckets["normal-expense"]["id"], "amount_rupees": 12500},
                {"bucket_id": buckets["fuel"]["id"], "amount_rupees": 5000},
                {"bucket_id": buckets["savings"]["id"], "amount_rupees": 7500},
                {"bucket_id": buckets["mutual-funds"]["id"], "amount_rupees": 7500},
                {"bucket_id": buckets["ring-for-gf"]["id"], "amount_rupees": 7500},
            ],
        },
    )
    assert good_resp.status_code == 201
    updated = {b["slug"]: b for b in good_resp.json()["buckets"]}
    assert updated["fuel"]["balance_rupees"] == 5000.0
    assert updated["ring-for-gf"]["goal_progress_pct"] == 7.5
    assert verify_ledger_invariants(db_session)


def test_expense_deduction_low_warning_and_hitl_overflow(
    client: TestClient, db_session: Session
):
    buckets = _bucket_map(client)
    alloc_resp = client.post(
        "/api/v1/income/allocate",
        json={
            "source": "Salary",
            "total_rupees": 10000,
            "allocations": [
                {"bucket_id": buckets["fuel"]["id"], "amount_rupees": 1000},
                {"bucket_id": buckets["normal-expense"]["id"], "amount_rupees": 4000},
                {"bucket_id": buckets["savings"]["id"], "amount_rupees": 3000},
                {"bucket_id": buckets["ring-for-gf"]["id"], "amount_rupees": 2000},
            ],
        },
    )
    assert alloc_resp.status_code == 201

    low_resp = client.post(
        "/api/v1/expenses",
        json={
            "description": "IndianOil Petrol",
            "amount_rupees": 850,
            "bucket_id": buckets["fuel"]["id"],
            "merchant": "IndianOil",
            "category_hint": "fuel",
        },
    )
    assert low_resp.status_code == 201
    body = low_resp.json()
    assert body["status"] == "COMMITTED"
    assert len(body["warnings"]) == 1
    assert body["warnings"][0]["warning_level"] == "LOW"
    assert body["warnings"][0]["remaining_rupees"] == 150.0

    overflow_resp = client.post(
        "/api/v1/expenses",
        json={
            "description": "Highway Full Tank",
            "amount_rupees": 500,
            "bucket_id": buckets["fuel"]["id"],
        },
    )
    assert overflow_resp.status_code == 201
    obody = overflow_resp.json()
    assert obody["status"] == "NEEDS_FALLBACK"
    assert obody["primary_available_rupees"] == 150.0
    assert obody["shortfall_rupees"] == 350.0
    assert obody["suggested_fallbacks"][0]["bucket_name"] == "Normal Expense"

    pending_id = obody["pending_overflow_id"]

    resolve_resp = client.post(
        f"/api/v1/expenses/pending-overflows/{pending_id}/resolve",
        json={
            "action": "deduct_split",
            "fallback_allocations": [
                {
                    "bucket_id": buckets["normal-expense"]["id"],
                    "amount_rupees": 350,
                }
            ],
        },
    )
    assert resolve_resp.status_code == 200
    rbody = resolve_resp.json()
    assert rbody["status"] == "COMMITTED"
    final_map = {b["slug"]: b for b in rbody["buckets"]}
    assert final_map["fuel"]["balance_rupees"] == 0.0
    assert final_map["fuel"]["warning_level"] == "EMPTY"
    assert final_map["normal-expense"]["balance_rupees"] == 3650.0
    assert verify_ledger_invariants(db_session)


def test_cancel_overflow_leaves_balances_untouched(
    client: TestClient, db_session: Session
):
    buckets = _bucket_map(client)
    client.post(
        "/api/v1/income/allocate",
        json={
            "source": "Bonus",
            "total_rupees": 1000,
            "allocations": [
                {"bucket_id": buckets["fuel"]["id"], "amount_rupees": 200},
                {"bucket_id": buckets["savings"]["id"], "amount_rupees": 800},
            ],
        },
    )
    overflow_resp = client.post(
        "/api/v1/expenses",
        json={
            "description": "Expensive Ride",
            "amount_rupees": 500,
            "bucket_id": buckets["fuel"]["id"],
        },
    )
    pending_id = overflow_resp.json()["pending_overflow_id"]

    cancel_resp = client.post(
        f"/api/v1/expenses/pending-overflows/{pending_id}/resolve",
        json={"action": "cancel"},
    )
    assert cancel_resp.status_code == 200
    assert cancel_resp.json()["status"] == "CANCELLED"
    final_map = {b["slug"]: b for b in cancel_resp.json()["buckets"]}
    assert final_map["fuel"]["balance_rupees"] == 200.0
    assert final_map["savings"]["balance_rupees"] == 800.0
    assert verify_ledger_invariants(db_session)


def test_multiple_goals_hide_edit_and_daily_analytics(
    client: TestClient, db_session: Session
):
    buckets = _bucket_map(client)
    ring_id = buckets["ring-for-gf"]["id"]

    # Hide Ring for GF and update its target
    patch_resp = client.patch(
        f"/api/v1/buckets/{ring_id}",
        json={"is_hidden": True, "goal_target_rupees": 120000},
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["is_hidden"] is True
    assert patch_resp.json()["goal_target_rupees"] == 120000.0

    # Add a second custom goal
    goal2_resp = client.post(
        "/api/v1/buckets",
        json={
            "name": "MacBook Pro Upgrade",
            "kind": "goal",
            "is_protected": True,
            "goal_target_rupees": 180000,
            "default_split_pct": 10,
        },
    )
    assert goal2_resp.status_code == 201
    assert goal2_resp.json()["kind"] == "goal"

    # Allocate & record two expenses today -> verify daily spend analytics
    client.post(
        "/api/v1/income/allocate",
        json={
            "source": "Salary",
            "total_rupees": 5000,
            "allocations": [
                {"bucket_id": buckets["normal-expense"]["id"], "amount_rupees": 5000}
            ],
        },
    )
    client.post(
        "/api/v1/expenses",
        json={
            "description": "Lunch",
            "amount_rupees": 350,
            "bucket_id": buckets["normal-expense"]["id"],
        },
    )
    client.post(
        "/api/v1/expenses",
        json={
            "description": "Coffee",
            "amount_rupees": 150,
            "bucket_id": buckets["normal-expense"]["id"],
        },
    )

    analytics_resp = client.get("/api/v1/dashboard/analytics?days=7")
    assert analytics_resp.status_code == 200
    data = analytics_resp.json()
    assert data["days"] == 7
    assert len(data["daily_series"]) == 7
    assert data["today_spent_rupees"] == 500.0
    assert data["total_period_spent_rupees"] == 500.0
    assert verify_ledger_invariants(db_session)


def test_revert_split_expense_restores_all_buckets_and_invariants(
    client: TestClient, db_session: Session
):
    buckets = _bucket_map(client)
    client.post(
        "/api/v1/income/allocate",
        json={
            "source": "Salary",
            "total_rupees": 1500,
            "allocations": [
                {"bucket_id": buckets["fuel"]["id"], "amount_rupees": 300},
                {"bucket_id": buckets["normal-expense"]["id"], "amount_rupees": 1200},
            ],
        },
    )
    ov = client.post(
        "/api/v1/expenses",
        json={
            "description": "Wrong Fuel Entry",
            "amount_rupees": 800,
            "bucket_id": buckets["fuel"]["id"],
        },
    ).json()
    pending_id = ov["pending_overflow_id"]
    expense_id = ov["expense"]["id"]

    client.post(
        f"/api/v1/expenses/pending-overflows/{pending_id}/resolve",
        json={
            "action": "deduct_split",
            "fallback_allocations": [
                {"bucket_id": buckets["normal-expense"]["id"], "amount_rupees": 500}
            ],
        },
    )

    rev_resp = client.post(f"/api/v1/expenses/{expense_id}/revert")
    assert rev_resp.status_code == 200
    rev_body = rev_resp.json()
    assert rev_body["status"] == "REVERSED"
    final_map = {b["slug"]: b for b in rev_body["buckets"]}
    assert final_map["fuel"]["balance_rupees"] == 300.0
    assert final_map["normal-expense"]["balance_rupees"] == 1200.0
    assert verify_ledger_invariants(db_session)
