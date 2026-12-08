from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.main import app
from app.services.ledger_service import verify_ledger_invariants


def test_multi_user_registration_isolation_and_delete_goal(
    client: TestClient, db_session: Session
):
    # 1. Unauthenticated requests are rejected
    with TestClient(app) as anon_client:
        unauth = anon_client.get("/api/v1/dashboard/summary")
        assert unauth.status_code == 401

    # 2. Register a second user (e.g. friend) and verify she gets her own isolated wallet
    reg_b = client.post(
        "/api/v1/auth/register",
        json={
            "email": "friend@example.com",
            "full_name": "Aarohi",
            "password": "friendpass123",
        },
    )
    assert reg_b.status_code == 201
    token_b = reg_b.json()["access_token"]
    headers_b = {"Authorization": f"Bearer {token_b}"}

    # 3. User A allocates income and creates a custom goal "Goa Trip"
    buckets_a = client.get("/api/v1/buckets").json()
    normal_a = next(b for b in buckets_a if b["slug"] == "normal-expense")
    alloc_payload = {
        "source": "Salary",
        "total_rupees": 5000,
        "allocations": [
            {
                "bucket_id": b["id"],
                "amount_rupees": 5000 if b["id"] == normal_a["id"] else 0,
            }
            for b in buckets_a
        ],
    }
    assert client.post("/api/v1/income/allocate", json=alloc_payload).status_code == 201

    goal_a = client.post(
        "/api/v1/buckets",
        json={
            "name": "Goa Trip",
            "kind": "goal",
            "goal_target_rupees": 20000,
        },
    )
    assert goal_a.status_code == 201
    goal_a_id = goal_a.json()["id"]

    # 4. User B has ₹0 allocated, cannot see User A's Goa Trip, and can create her own Goa Trip
    summary_b = client.get("/api/v1/dashboard/summary", headers=headers_b).json()
    assert summary_b["total_allocated_rupees"] == 0
    assert all(b["kind"] != "goal" for b in summary_b["buckets"])
    assert all(b["id"] != goal_a_id for b in summary_b["buckets"])

    goal_b = client.post(
        "/api/v1/buckets",
        headers=headers_b,
        json={"name": "Goa Trip", "kind": "goal", "goal_target_rupees": 15000},
    )
    assert goal_b.status_code == 201
    goal_b_id = goal_b.json()["id"]

    # 5. Unused goal deletes cleanly (hard delete)
    del_b = client.delete(f"/api/v1/buckets/{goal_b_id}", headers=headers_b)
    assert del_b.status_code == 200
    assert del_b.json()["status"] == "DELETED"

    # 6. Goal with balance + history requires transfer target, then archives cleanly
    assert (
        client.post(
            "/api/v1/buckets/transfer",
            json={
                "from_bucket_id": normal_a["id"],
                "to_bucket_id": goal_a_id,
                "amount_rupees": 1200,
                "note": "Save for Goa",
            },
        ).status_code
        == 200
    )

    fail_del = client.delete(f"/api/v1/buckets/{goal_a_id}")
    assert fail_del.status_code == 400

    arch_a = client.delete(
        f"/api/v1/buckets/{goal_a_id}?transfer_to_bucket_id={normal_a['id']}"
    )
    assert arch_a.status_code == 200
    assert arch_a.json()["status"] == "ARCHIVED"

    buckets_a_after = client.get("/api/v1/buckets").json()
    assert all(b["id"] != goal_a_id for b in buckets_a_after)
    normal_a_after = next(b for b in buckets_a_after if b["id"] == normal_a["id"])
    assert normal_a_after["balance_rupees"] == 5000
    assert verify_ledger_invariants(db_session)
