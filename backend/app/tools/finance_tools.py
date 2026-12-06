from typing import Any

from google.genai import types
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.core.money import format_inr, paise_to_rupees, rupees_to_paise
from app.models.ledger import Bucket, Expense, ExpenseStatus
from app.schemas.ledger import (
    AllocationItem,
    CashReceiveRequest,
    ExpenseCreateRequest,
    FallbackSplitItem,
    IncomeAllocateRequest,
    ResolveOverflowRequest,
)
from app.services import cash_service, ledger_service


def resolve_bucket_by_ref(db: Session, bucket_ref: str, user_id: str) -> Bucket:
    """Resolve a bucket by exact ID, slug, name, or partial case-insensitive match."""
    buckets = ledger_service.list_buckets(db, user_id)
    ref = bucket_ref.strip().lower()

    for b in buckets:
        if b.id == bucket_ref or b.slug == ref or b.name.lower() == ref:
            return b

    # Fuzzy alias / substring match for natural language convenience
    aliases = {
        "petrol": "fuel",
        "diesel": "fuel",
        "gas": "fuel",
        "food": "normal-expense",
        "groceries": "normal-expense",
        "dinner": "normal-expense",
        "lunch": "normal-expense",
        "daily": "normal-expense",
        "mom": "parents",
        "dad": "parents",
        "family": "parents",
        "sip": "mutual-funds",
        "mf": "mutual-funds",
        "mutual fund": "mutual-funds",
        "ring": "ring-for-gf",
        "gf": "ring-for-gf",
        "saving": "savings",
    }
    mapped_slug = aliases.get(ref)
    if mapped_slug:
        for b in buckets:
            if b.slug == mapped_slug:
                return b

    for b in buckets:
        if ref in b.name.lower() or ref in b.slug:
            return b

    # Fallback to Normal Expense if ambiguous
    for b in buckets:
        if b.slug == "normal-expense":
            return b
    return buckets[0]


def list_buckets_tool(
    db: Session, user_id: str, include_hidden: bool = False
) -> dict[str, Any]:
    """Return current balances, warnings, and goal progress for buckets."""
    buckets = ledger_service.list_buckets(db, user_id)
    items = [ledger_service.to_bucket_out(b).model_dump(mode="json") for b in buckets if include_hidden or not b.is_hidden]
    return {
        "buckets": items,
        "summary": f"Found {len(items)} buckets.",
    }


def get_spending_snapshot_tool(
    db: Session, user_id: str, days: int = 14
) -> dict[str, Any]:
    """Return period spending velocity, average daily spend, and bucket totals."""
    summary = ledger_service.get_dashboard_summary(db, user_id)
    analytics = ledger_service.get_dashboard_analytics(db, user_id, days=days)
    return {
        "total_allocated_rupees": summary.total_allocated_rupees,
        "total_balance_rupees": summary.total_balance_rupees,
        "total_spent_rupees": summary.total_spent_rupees,
        "today_spent_rupees": analytics.today_spent_rupees,
        "avg_daily_spend_rupees": analytics.avg_daily_spend_rupees,
        "peak_day_label": analytics.peak_day_label,
        "peak_day_rupees": analytics.peak_day_rupees,
        "top_buckets": [b.model_dump(mode="json") for b in analytics.bucket_spend[:4]],
        "summary": (
            f"Available {format_inr(rupees_to_paise(summary.total_balance_rupees))}; "
            f"today spent {format_inr(rupees_to_paise(analytics.today_spent_rupees))}."
        ),
    }


def record_expense_tool(
    db: Session,
    user_id: str,
    description: str,
    amount_rupees: float,
    bucket_name: str,
    merchant: str | None = None,
    payment_mode: str = "bucket",
    cash_source_hint: str | None = None,
) -> dict[str, Any]:
    """Record a bucket or physical cash expense into the deterministic ledger."""
    bucket = resolve_bucket_by_ref(db, bucket_name, user_id)
    mode = "cash" if payment_mode == "cash" else "bucket"
    try:
        res = ledger_service.record_expense(
            db,
            ExpenseCreateRequest(
                description=description,
                amount_rupees=amount_rupees,
                bucket_id=bucket.id,
                merchant=merchant,
                payment_mode=mode,  # type: ignore[arg-type]
                cash_source_hint=cash_source_hint,
            ),
            user_id,
        )
    except Exception as exc:
        detail = getattr(exc, "detail", str(exc))
        return {
            "status": "ERROR",
            "message": str(detail),
            "warnings": [],
            "pending_overflow": None,
            "summary": f"ERROR: {detail}",
        }

    pending = None
    if res.status == "NEEDS_FALLBACK":
        all_pending = ledger_service.list_pending_overflows(db, user_id)
        pending = next(
            (p for p in all_pending if p.pending_overflow_id == res.pending_overflow_id),
            None,
        )
    return {
        "status": res.status,
        "expense_id": res.expense.id,
        "payment_mode": mode,
        "message": res.message,
        "bucket_name": bucket.name,
        "warnings": [w.model_dump(mode="json") for w in res.warnings],
        "pending_overflow": pending.model_dump(mode="json") if pending else None,
        "summary": f"{res.status} ({mode}): {description} ({amount_rupees} INR) -> {bucket.name}",
    }


def receive_cash_tool(
    db: Session,
    user_id: str,
    source: str,
    amount_rupees: float,
    purpose: str | None = None,
) -> dict[str, Any]:
    """Record physical cash received from someone or an ATM withdrawal as a traceable CashLot."""
    lot = cash_service.receive_cash(
        db,
        CashReceiveRequest(source=source, amount_rupees=amount_rupees, purpose=purpose),
        user_id,
    )
    return {
        "status": "COMMITTED",
        "cash_lot": lot.model_dump(mode="json"),
        "message": (
            f"Recorded {format_inr(rupees_to_paise(lot.initial_rupees))} physical cash "
            f"from {lot.source}"
            + (f" ({lot.purpose})" if lot.purpose else "")
            + "."
        ),
        "summary": f"CashLot created: {lot.source} ({lot.initial_rupees} INR)",
    }


def list_cash_lots_tool(
    db: Session, user_id: str, source_filter: str | None = None
) -> dict[str, Any]:
    """Return physical cash lots and their itemized spend history."""
    lots = cash_service.list_cash_lots(db, user_id, include_empty=True)
    if source_filter:
        q = source_filter.strip().lower()
        filtered = [l for l in lots if q in l.source.lower()]
        if filtered:
            lots = filtered
    total_paise = cash_service.total_cash_paise(db, user_id)
    return {
        "total_cash_rupees": paise_to_rupees(total_paise),
        "cash_lots": [l.model_dump(mode="json") for l in lots],
        "summary": f"Found {len(lots)} cash lot(s), total cash in hand {format_inr(total_paise)}.",
    }


def allocate_income_tool(
    db: Session,
    user_id: str,
    source: str,
    total_rupees: float,
) -> dict[str, Any]:
    """Allocate income across buckets using their configured default_split_pct."""
    buckets = ledger_service.list_buckets(db, user_id)
    total_paise = rupees_to_paise(total_rupees)
    total_pct = sum(b.default_split_pct for b in buckets) or 100.0

    alloc_items: list[AllocationItem] = []
    assigned_paise = 0
    for idx, b in enumerate(buckets):
        if idx == len(buckets) - 1:
            paise = max(0, total_paise - assigned_paise)
        else:
            paise = int(round(total_paise * (b.default_split_pct / total_pct)))
            assigned_paise += paise
        alloc_items.append(
            AllocationItem(bucket_id=b.id, amount_rupees=paise_to_rupees(paise))
        )

    res = ledger_service.allocate_income(
        db,
        IncomeAllocateRequest(
            source=source,
            total_rupees=total_rupees,
            allocations=alloc_items,
        ),
        user_id,
    )
    return {
        "status": "COMMITTED",
        "message": res.message,
        "summary": res.message,
    }


def resolve_overflow_tool(
    db: Session,
    user_id: str,
    pending_overflow_id: str,
    action: str,
    fallback_bucket_name: str | None = None,
) -> dict[str, Any]:
    """Resolve or cancel a pending HITL overflow checkpoint."""
    pending_list = ledger_service.list_pending_overflows(db, user_id)
    target = next(
        (p for p in pending_list if p.pending_overflow_id == pending_overflow_id),
        None,
    )
    if not target:
        return {
            "status": "ERROR",
            "message": "No active pending overflow found with that ID.",
            "summary": "Pending overflow not found.",
        }

    if action == "cancel":
        res = ledger_service.resolve_overflow(
            db,
            pending_overflow_id,
            ResolveOverflowRequest(action="cancel", fallback_allocations=[]),
            user_id,
        )
        return {
            "status": res.status,
            "message": res.message,
            "warnings": [w.model_dump(mode="json") for w in res.warnings],
            "summary": res.message,
        }

    if not fallback_bucket_name:
        return {
            "status": "ERROR",
            "message": "Please specify which fallback bucket to deduct the shortfall from.",
            "summary": "Missing fallback bucket name.",
        }

    fb_bucket = resolve_bucket_by_ref(db, fallback_bucket_name, user_id)
    res = ledger_service.resolve_overflow(
        db,
        pending_overflow_id,
        ResolveOverflowRequest(
            action="deduct_split",
            fallback_allocations=[
                FallbackSplitItem(
                    bucket_id=fb_bucket.id, amount_rupees=target.shortfall_rupees
                )
            ],
        ),
        user_id,
    )
    return {
        "status": res.status,
        "expense_id": res.expense.id,
        "message": res.message,
        "warnings": [w.model_dump(mode="json") for w in res.warnings],
        "used_protected_bucket": fb_bucket.is_protected,
        "fallback_bucket_name": fb_bucket.name,
        "summary": res.message,
    }


def revert_expense_tool(
    db: Session, user_id: str, expense_id: str | None = None
) -> dict[str, Any]:
    """Revert a committed expense (defaults to the most recent committed expense)."""
    target_id = expense_id
    if not target_id:
        latest = db.scalar(
            select(Expense)
            .where(Expense.user_id == user_id, Expense.status == ExpenseStatus.COMMITTED)
            .order_by(desc(Expense.created_at))
            .limit(1)
        )
        if not latest:
            return {
                "status": "ERROR",
                "message": "There are no committed expenses left to revert.",
                "summary": "No committed expense to revert.",
            }
        target_id = latest.id

    res = ledger_service.revert_expense(db, target_id, user_id)
    return {
        "status": res.status,
        "expense_id": res.expense.id,
        "message": res.message,
        "summary": res.message,
    }


def get_coaching_insights_tool(
    db: Session,
    user_id: str,
    question: str = "Where can I save more?",
    period_days: int = 30,
) -> dict[str, Any]:
    """Run CoachAgent behavioral analysis over spending patterns and goals."""
    from app.agents import coach_agent

    return coach_agent.generate_coaching_reply(
        db, user_id=user_id, user_question=question, period_days=period_days
    )


def search_spending_memory_tool(
    db: Session, user_id: str, query: str
) -> dict[str, Any]:
    """Recall past expenses or coaching notes via semantic pattern memory."""
    from app.agents import coach_agent

    return coach_agent.search_memory_for_agent(db, user_id=user_id, query=query)


GEMINI_TOOL_DECLARATIONS = types.Tool(
    function_declarations=[
        types.FunctionDeclaration(
            name="record_expense",
            description="Log a user expense and deduct it from the appropriate budget bucket.",
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={
                    "description": types.Schema(
                        type=types.Type.STRING,
                        description="Short description of the expense, e.g. 'Petrol refill' or 'Dinner'",
                    ),
                    "amount_rupees": types.Schema(
                        type=types.Type.NUMBER,
                        description="Exact expense amount in Indian Rupees (INR).",
                    ),
                    "bucket_name": types.Schema(
                        type=types.Type.STRING,
                        description="Target bucket name such as 'Fuel', 'Normal Expense', 'Parents', 'Savings', 'Mutual Funds', or 'Ring for GF'.",
                    ),
                    "merchant": types.Schema(
                        type=types.Type.STRING,
                        description="Optional merchant name, e.g. 'IndianOil' or 'Zomato'.",
                    ),
                    "payment_mode": types.Schema(
                        type=types.Type.STRING,
                        description="Either 'bucket' (bank/UPI salary bucket, default) or 'cash' (physical cash in hand).",
                    ),
                    "cash_source_hint": types.Schema(
                        type=types.Type.STRING,
                        description="Optional name of person/source if user specified which cash lot to spend from, e.g. 'Rahul'.",
                    ),
                },
                required=["description", "amount_rupees", "bucket_name"],
            ),
        ),
        types.FunctionDeclaration(
            name="receive_cash",
            description="Record physical cash received from someone (e.g. friend repayment, parent gift) or ATM withdrawal so its usage can be traced.",
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={
                    "source": types.Schema(
                        type=types.Type.STRING,
                        description="Who gave the cash or source, e.g. 'Rahul', 'Dad', 'ATM'.",
                    ),
                    "amount_rupees": types.Schema(
                        type=types.Type.NUMBER,
                        description="Amount of cash received in INR.",
                    ),
                    "purpose": types.Schema(
                        type=types.Type.STRING,
                        description="Optional note or purpose for the cash.",
                    ),
                },
                required=["source", "amount_rupees"],
            ),
        ),
        types.FunctionDeclaration(
            name="list_cash_lots",
            description="Inspect remaining physical cash in hand and trace itemized expenses paid from specific cash lots.",
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={
                    "source_filter": types.Schema(
                        type=types.Type.STRING,
                        description="Optional person or source name to filter, e.g. 'Rahul'.",
                    ),
                },
            ),
        ),
        types.FunctionDeclaration(
            name="allocate_income",
            description="Allocate salary or side income across the user's configured buckets.",
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={
                    "source": types.Schema(
                        type=types.Type.STRING,
                        description="Income source, e.g. 'Monthly Salary' or 'Freelance'.",
                    ),
                    "total_rupees": types.Schema(
                        type=types.Type.NUMBER,
                        description="Total income amount in INR.",
                    ),
                },
                required=["source", "total_rupees"],
            ),
        ),
        types.FunctionDeclaration(
            name="resolve_overflow",
            description="Resolve or cancel an awaiting pending overflow by deducting the shortfall from a chosen fallback bucket.",
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={
                    "pending_overflow_id": types.Schema(
                        type=types.Type.STRING,
                        description="The ID of the active pending overflow.",
                    ),
                    "action": types.Schema(
                        type=types.Type.STRING,
                        description="Either 'deduct_split' or 'cancel'.",
                    ),
                    "fallback_bucket_name": types.Schema(
                        type=types.Type.STRING,
                        description="Fallback bucket name when action is 'deduct_split'.",
                    ),
                },
                required=["pending_overflow_id", "action"],
            ),
        ),
        types.FunctionDeclaration(
            name="get_spending_snapshot",
            description="Get overall liquidity, today's spend, daily average spend, and top spending buckets.",
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={
                    "days": types.Schema(
                        type=types.Type.INTEGER,
                        description="Lookback window in days (default 14).",
                    ),
                },
            ),
        ),
        types.FunctionDeclaration(
            name="list_buckets",
            description="List all visible budget buckets with balances, warnings, and goal progress.",
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={
                    "include_hidden": types.Schema(
                        type=types.Type.BOOLEAN,
                        description="Whether to include hidden private goals.",
                    ),
                },
            ),
        ),
        types.FunctionDeclaration(
            name="revert_expense",
            description="Undo or revert a mistaken committed expense, restoring exact funds back into all affected buckets.",
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={
                    "expense_id": types.Schema(
                        type=types.Type.STRING,
                        description="Optional expense ID to revert; omit to revert the most recent committed expense.",
                    ),
                },
            ),
        ),
        types.FunctionDeclaration(
            name="get_coaching_insights",
            description="Analyze the user's spending patterns, weekend spikes, merchant leaks, bucket runway, and goal pace to give improvement advice.",
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={
                    "question": types.Schema(
                        type=types.Type.STRING,
                        description="The user's question about their spending habits or saving goals.",
                    ),
                    "period_days": types.Schema(
                        type=types.Type.INTEGER,
                        description="Lookback window in days (default 30).",
                    ),
                },
            ),
        ),
        types.FunctionDeclaration(
            name="search_spending_memory",
            description="Search past expense memories and saved coaching notes semantically (e.g. 'What did I spend on Zomato or petrol?').",
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={
                    "query": types.Schema(
                        type=types.Type.STRING,
                        description="Search query describing merchant, category, or habit.",
                    ),
                },
                required=["query"],
            ),
        ),
    ]
)
