import re
from datetime import datetime, timedelta, timezone
from typing import Literal

from fastapi import HTTPException, status
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from app.core.money import format_inr, paise_to_rupees, rupees_to_paise
from app.models.ledger import (
    Bucket,
    BucketKind,
    CashLot,
    Expense,
    ExpenseStatus,
    IncomeEvent,
    LedgerEntry,
    LedgerEntryType,
    PendingOverflow,
)
from app.services import cash_service
from app.schemas.ledger import (
    BucketCreate,
    BucketOut,
    BucketSpendOut,
    BucketUpdate,
    BucketWarningOut,
    DailySpendPointOut,
    DashboardAnalyticsOut,
    DashboardSummaryOut,
    ExpenseCreateRequest,
    ExpenseCreateResponse,
    ExpenseOut,
    FallbackOptionOut,
    IncomeAllocateRequest,
    IncomeAllocateResponse,
    LedgerEntryOut,
    PendingOverflowOut,
    ResolveOverflowRequest,
    ResolveOverflowResponse,
    RevertExpenseResponse,
    TransferRequest,
)


def _slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.strip().lower()).strip("-")
    if not slug:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Bucket name must contain alphanumeric characters.",
        )
    return slug


def _compute_warning_level(bucket: Bucket) -> Literal["NONE", "LOW", "EMPTY"]:
    if bucket.allocated_paise == 0 and bucket.balance_paise == 0:
        return "NONE"
    if bucket.balance_paise <= 0:
        return "EMPTY"
    threshold_paise = (bucket.allocated_paise * bucket.low_threshold_pct) // 100
    if bucket.balance_paise <= threshold_paise:
        return "LOW"
    return "NONE"


def _compute_remaining_pct(bucket: Bucket) -> float:
    if bucket.allocated_paise <= 0:
        return 0.0
    return round((bucket.balance_paise / bucket.allocated_paise) * 100.0, 1)


def to_bucket_out(bucket: Bucket) -> BucketOut:
    spent_paise = max(0, bucket.allocated_paise - bucket.balance_paise)
    goal_target_rupees = (
        paise_to_rupees(bucket.goal_target_paise)
        if bucket.goal_target_paise is not None
        else None
    )
    goal_progress_pct = None
    if bucket.goal_target_paise and bucket.goal_target_paise > 0:
        goal_progress_pct = round(
            min(100.0, (bucket.balance_paise / bucket.goal_target_paise) * 100.0), 1
        )

    return BucketOut(
        id=bucket.id,
        name=bucket.name,
        slug=bucket.slug,
        kind=bucket.kind,
        allocated_rupees=paise_to_rupees(bucket.allocated_paise),
        balance_rupees=paise_to_rupees(bucket.balance_paise),
        spent_rupees=paise_to_rupees(spent_paise),
        remaining_pct=_compute_remaining_pct(bucket),
        warning_level=_compute_warning_level(bucket),
        low_threshold_pct=bucket.low_threshold_pct,
        default_split_pct=bucket.default_split_pct,
        is_protected=bucket.is_protected,
        is_hidden=bucket.is_hidden,
        goal_target_rupees=goal_target_rupees,
        goal_progress_pct=goal_progress_pct,
        goal_deadline=bucket.goal_deadline,
    )


def _build_warning(bucket: Bucket) -> BucketWarningOut | None:
    level = _compute_warning_level(bucket)
    if level == "NONE":
        return None
    pct = _compute_remaining_pct(bucket)
    if level == "EMPTY":
        msg = (
            f"{bucket.name} is now empty (₹0 left). "
            "If you spend from it again, I'll ask which bucket should cover the shortfall."
        )
    else:
        msg = (
            f"{bucket.name} is running low: {format_inr(bucket.balance_paise)} left "
            f"({pct}% of allocated funds)."
        )
    return BucketWarningOut(
        bucket_id=bucket.id,
        bucket_name=bucket.name,
        warning_level=level,
        remaining_rupees=paise_to_rupees(bucket.balance_paise),
        remaining_pct=pct,
        message=msg,
    )


def _rank_fallback_options(
    buckets: list[Bucket], primary_bucket_id: str, shortfall_paise: int
) -> list[FallbackOptionOut]:
    candidates = [
        b
        for b in buckets
        if b.id != primary_bucket_id and b.balance_paise > 0 and not b.is_hidden
    ]
    kind_priority = {
        BucketKind.FLEXIBLE: 0,
        BucketKind.INVESTMENT: 1,
        BucketKind.GOAL: 2,
        BucketKind.FIXED_OBLIGATION: 3,
    }
    candidates.sort(
        key=lambda b: (
            b.is_protected,
            not (b.balance_paise >= shortfall_paise),
            kind_priority.get(b.kind, 9),
            -b.balance_paise,
        )
    )
    return [
        FallbackOptionOut(
            bucket_id=b.id,
            bucket_name=b.name,
            kind=b.kind,
            available_rupees=paise_to_rupees(b.balance_paise),
            can_cover_full=b.balance_paise >= shortfall_paise,
            is_protected=b.is_protected,
            suggested_deduct_rupees=paise_to_rupees(min(b.balance_paise, shortfall_paise)),
        )
        for b in candidates
    ]


def list_buckets(db: Session, user_id: str) -> list[Bucket]:
    return list(
        db.scalars(
            select(Bucket)
            .where(Bucket.user_id == user_id, Bucket.is_archived == False)  # noqa: E712
            .order_by(Bucket.created_at)
        ).all()
    )


def create_bucket(db: Session, payload: BucketCreate, user_id: str) -> Bucket:
    slug = _slugify(payload.name)
    existing = db.scalar(
        select(Bucket).where(
            Bucket.user_id == user_id,
            Bucket.is_archived == False,  # noqa: E712
            (Bucket.slug == slug) | (Bucket.name == payload.name.strip()),
        )
    )
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Bucket '{payload.name}' already exists.",
        )

    bucket = Bucket(
        user_id=user_id,
        name=payload.name.strip(),
        slug=slug,
        kind=payload.kind,
        low_threshold_pct=payload.low_threshold_pct,
        default_split_pct=payload.default_split_pct,
        is_protected=payload.is_protected,
        is_hidden=payload.is_hidden,
        goal_target_paise=(
            rupees_to_paise(payload.goal_target_rupees)
            if payload.goal_target_rupees is not None
            else None
        ),
        goal_deadline=payload.goal_deadline,
    )
    db.add(bucket)
    db.commit()
    db.refresh(bucket)
    return bucket


def update_bucket(
    db: Session, bucket_id: str, payload: BucketUpdate, user_id: str
) -> Bucket:
    bucket = db.get(Bucket, bucket_id)
    if not bucket or bucket.user_id != user_id or bucket.is_archived:
        raise HTTPException(status_code=404, detail="Bucket not found.")

    if payload.name is not None:
        clean_name = payload.name.strip()
        new_slug = _slugify(clean_name)
        conflict = db.scalar(
            select(Bucket).where(
                Bucket.user_id == user_id,
                Bucket.id != bucket_id,
                Bucket.is_archived == False,  # noqa: E712
                (Bucket.slug == new_slug) | (Bucket.name == clean_name),
            )
        )
        if conflict:
            raise HTTPException(status_code=409, detail="Another bucket uses that name.")
        bucket.name = clean_name
        bucket.slug = new_slug

    if payload.kind is not None:
        bucket.kind = payload.kind
    if payload.low_threshold_pct is not None:
        bucket.low_threshold_pct = payload.low_threshold_pct
    if payload.default_split_pct is not None:
        bucket.default_split_pct = payload.default_split_pct
    if payload.is_protected is not None:
        bucket.is_protected = payload.is_protected
    if payload.is_hidden is not None:
        bucket.is_hidden = payload.is_hidden
    if payload.goal_target_rupees is not None:
        bucket.goal_target_paise = rupees_to_paise(payload.goal_target_rupees)
    if payload.goal_deadline is not None:
        bucket.goal_deadline = payload.goal_deadline

    db.commit()
    db.refresh(bucket)
    return bucket


def delete_bucket(
    db: Session,
    bucket_id: str,
    user_id: str,
    transfer_to_bucket_id: str | None = None,
) -> dict:
    """Delete an unused bucket/goal or archive one with history after moving any balance."""
    bucket = db.get(Bucket, bucket_id)
    if not bucket or bucket.user_id != user_id or bucket.is_archived:
        raise HTTPException(status_code=404, detail="Bucket or goal not found.")

    if bucket.balance_paise > 0:
        if not transfer_to_bucket_id or transfer_to_bucket_id == bucket.id:
            raise HTTPException(
                status_code=400,
                detail=(
                    f"'{bucket.name}' still has {format_inr(bucket.balance_paise)}. "
                    "Choose a target bucket to transfer the remaining balance before deleting."
                ),
            )
        dst = db.get(Bucket, transfer_to_bucket_id)
        if not dst or dst.user_id != user_id or dst.is_archived:
            raise HTTPException(status_code=404, detail="Target bucket not found.")

        move_paise = bucket.balance_paise
        bucket.balance_paise = 0
        dst.balance_paise += move_paise
        db.add(
            LedgerEntry(
                user_id=user_id,
                bucket_id=bucket.id,
                entry_type=LedgerEntryType.TRANSFER_OUT,
                delta_paise=-move_paise,
                balance_after_paise=0,
                note=f"Closing '{bucket.name}' -> moved to {dst.name}",
            )
        )
        db.add(
            LedgerEntry(
                user_id=user_id,
                bucket_id=dst.id,
                entry_type=LedgerEntryType.TRANSFER_IN,
                delta_paise=move_paise,
                balance_after_paise=dst.balance_paise,
                note=f"Closed '{bucket.name}' balance transfer",
            )
        )

    has_ledger = db.scalar(
        select(func.count(LedgerEntry.id)).where(LedgerEntry.bucket_id == bucket.id)
    )
    has_expenses = db.scalar(
        select(func.count(Expense.id)).where(Expense.primary_bucket_id == bucket.id)
    )
    has_history = bool((has_ledger or 0) > 0 or (has_expenses or 0) > 0)

    bucket_name = bucket.name
    if has_history:
        short_id = bucket.id[:6]
        bucket.is_archived = True
        bucket.is_hidden = True
        bucket.name = f"{bucket.name} (archived-{short_id})"
        bucket.slug = f"{bucket.slug}-archived-{short_id}"
        db.commit()
        return {
            "status": "ARCHIVED",
            "message": f"Archived '{bucket_name}' while preserving your immutable audit history.",
        }

    db.delete(bucket)
    db.commit()
    return {
        "status": "DELETED",
        "message": f"Deleted '{bucket_name}'.",
    }


def allocate_income(
    db: Session, payload: IncomeAllocateRequest, user_id: str
) -> IncomeAllocateResponse:
    total_paise = rupees_to_paise(payload.total_rupees)
    seen_ids: set[str] = set()
    alloc_pairs: list[tuple[str, int]] = []
    allocated_sum = 0

    for item in payload.allocations:
        if item.bucket_id in seen_ids:
            raise HTTPException(
                status_code=400, detail="Duplicate bucket_id in allocations."
            )
        seen_ids.add(item.bucket_id)
        paise = rupees_to_paise(item.amount_rupees)
        allocated_sum += paise
        if paise > 0:
            alloc_pairs.append((item.bucket_id, paise))

    if allocated_sum != total_paise:
        raise HTTPException(
            status_code=400,
            detail=(
                f"Allocation sum ({format_inr(allocated_sum)}) must equal "
                f"total income ({format_inr(total_paise)})."
            ),
        )

    if not alloc_pairs:
        raise HTTPException(status_code=400, detail="At least one positive allocation is required.")

    buckets = list_buckets(db, user_id)
    bucket_map = {b.id: b for b in buckets}
    for bucket_id, _ in alloc_pairs:
        if bucket_id not in bucket_map:
            raise HTTPException(status_code=404, detail=f"Bucket {bucket_id} not found.")

    income_event = IncomeEvent(
        user_id=user_id,
        source=payload.source.strip(),
        total_paise=total_paise,
        notes=payload.notes,
    )
    db.add(income_event)
    db.flush()

    for bucket_id, paise in alloc_pairs:
        bucket = bucket_map[bucket_id]
        bucket.allocated_paise += paise
        bucket.balance_paise += paise
        db.add(
            LedgerEntry(
                user_id=user_id,
                bucket_id=bucket.id,
                entry_type=LedgerEntryType.ALLOCATION,
                delta_paise=paise,
                balance_after_paise=bucket.balance_paise,
                income_event_id=income_event.id,
                note=f"Income allocation from {income_event.source}",
            )
        )

    db.commit()
    refreshed = list_buckets(db, user_id)
    return IncomeAllocateResponse(
        income_event_id=income_event.id,
        source=income_event.source,
        total_rupees=paise_to_rupees(total_paise),
        buckets=[to_bucket_out(b) for b in refreshed],
        message=(
            f"Allocated {format_inr(total_paise)} from '{income_event.source}' "
            f"across {len(alloc_pairs)} buckets."
        ),
    )


def record_expense(
    db: Session, payload: ExpenseCreateRequest, user_id: str
) -> ExpenseCreateResponse:
    amount_paise = rupees_to_paise(payload.amount_rupees)
    bucket = db.get(Bucket, payload.bucket_id)
    if not bucket or bucket.user_id != user_id or bucket.is_archived:
        raise HTTPException(status_code=404, detail="Primary bucket not found.")

    if payload.payment_mode == "cash":
        return cash_service.record_cash_expense(db, payload, bucket, user_id)

    if bucket.balance_paise >= amount_paise:
        bucket.balance_paise -= amount_paise
        expense = Expense(
            user_id=user_id,
            description=payload.description.strip(),
            merchant=payload.merchant.strip() if payload.merchant else None,
            category_hint=payload.category_hint.strip() if payload.category_hint else None,
            amount_paise=amount_paise,
            primary_bucket_id=bucket.id,
            status=ExpenseStatus.COMMITTED,
        )
        db.add(expense)
        db.flush()

        db.add(
            LedgerEntry(
                user_id=user_id,
                bucket_id=bucket.id,
                entry_type=LedgerEntryType.DEBIT,
                delta_paise=-amount_paise,
                balance_after_paise=bucket.balance_paise,
                expense_id=expense.id,
                note=expense.description,
            )
        )
        db.commit()
        db.refresh(expense)
        db.refresh(bucket)

        from app.memory import pattern_store

        pattern_store.index_expense_memory(db, expense, bucket.name, user_id=user_id)

        warning = _build_warning(bucket)
        warnings = [warning] if warning else []
        message = (
            f"Deducted {format_inr(amount_paise)} from {bucket.name}. "
            f"Remaining balance: {format_inr(bucket.balance_paise)}."
        )
        if warning:
            message = f"{message} {warning.message}"

        return ExpenseCreateResponse(
            status="COMMITTED",
            expense=ExpenseOut(
                id=expense.id,
                description=expense.description,
                merchant=expense.merchant,
                category_hint=expense.category_hint,
                amount_rupees=paise_to_rupees(expense.amount_paise),
                primary_bucket_id=bucket.id,
                primary_bucket_name=bucket.name,
                status=expense.status,
                incurred_at=expense.incurred_at,
                created_at=expense.created_at,
            ),
            message=message,
            warnings=warnings,
        )

    primary_available = bucket.balance_paise
    shortfall = amount_paise - primary_available
    expense = Expense(
        user_id=user_id,
        description=payload.description.strip(),
        merchant=payload.merchant.strip() if payload.merchant else None,
        category_hint=payload.category_hint.strip() if payload.category_hint else None,
        amount_paise=amount_paise,
        primary_bucket_id=bucket.id,
        status=ExpenseStatus.AWAITING_FALLBACK,
    )
    db.add(expense)
    db.flush()

    pending = PendingOverflow(
        user_id=user_id,
        expense_id=expense.id,
        primary_bucket_id=bucket.id,
        primary_available_paise=primary_available,
        shortfall_paise=shortfall,
        status="PENDING",
    )
    db.add(pending)
    db.commit()
    db.refresh(expense)
    db.refresh(pending)

    all_buckets = list_buckets(db, user_id)
    fallbacks = _rank_fallback_options(all_buckets, bucket.id, shortfall)

    if primary_available > 0:
        prompt = (
            f"{bucket.name} only has {format_inr(primary_available)} left, "
            f"which is {format_inr(shortfall)} short for '{expense.description}' "
            f"({format_inr(amount_paise)}). Which bucket should I deduct the remaining "
            f"{format_inr(shortfall)} from?"
        )
    else:
        prompt = (
            f"{bucket.name} is exhausted (₹0 left). "
            f"Which bucket should I deduct {format_inr(shortfall)} for "
            f"'{expense.description}' from?"
        )

    return ExpenseCreateResponse(
        status="NEEDS_FALLBACK",
        expense=ExpenseOut(
            id=expense.id,
            description=expense.description,
            merchant=expense.merchant,
            category_hint=expense.category_hint,
            amount_rupees=paise_to_rupees(expense.amount_paise),
            primary_bucket_id=bucket.id,
            primary_bucket_name=bucket.name,
            status=expense.status,
            incurred_at=expense.incurred_at,
            created_at=expense.created_at,
        ),
        message=prompt,
        pending_overflow_id=pending.id,
        primary_available_rupees=paise_to_rupees(primary_available),
        shortfall_rupees=paise_to_rupees(shortfall),
        suggested_fallbacks=fallbacks,
    )


def resolve_overflow(
    db: Session, pending_id: str, payload: ResolveOverflowRequest, user_id: str
) -> ResolveOverflowResponse:
    pending = db.get(PendingOverflow, pending_id)
    if not pending or pending.user_id != user_id:
        raise HTTPException(status_code=404, detail="Pending overflow request not found.")
    if pending.status != "PENDING":
        raise HTTPException(
            status_code=409, detail=f"Pending overflow is already {pending.status}."
        )

    expense = db.get(Expense, pending.expense_id)
    primary_bucket = db.get(Bucket, pending.primary_bucket_id)
    if not expense or not primary_bucket:
        raise HTTPException(status_code=404, detail="Linked expense or bucket not found.")

    if payload.action == "cancel":
        pending.status = "CANCELLED"
        pending.resolved_at = datetime.now(timezone.utc)
        expense.status = ExpenseStatus.CANCELLED
        db.commit()
        db.refresh(expense)
        buckets = list_buckets(db, user_id)
        return ResolveOverflowResponse(
            status="CANCELLED",
            expense=ExpenseOut(
                id=expense.id,
                description=expense.description,
                merchant=expense.merchant,
                category_hint=expense.category_hint,
                amount_rupees=paise_to_rupees(expense.amount_paise),
                primary_bucket_id=primary_bucket.id,
                primary_bucket_name=primary_bucket.name,
                status=expense.status,
                incurred_at=expense.incurred_at,
                created_at=expense.created_at,
            ),
            message=f"Cancelled pending expense '{expense.description}'. No balances changed.",
            buckets=[to_bucket_out(b) for b in buckets],
        )

    if not payload.fallback_allocations:
        raise HTTPException(
            status_code=400, detail="Choose at least one fallback bucket to cover the shortfall."
        )

    if primary_bucket.balance_paise < pending.primary_available_paise:
        raise HTTPException(
            status_code=409,
            detail=(
                f"{primary_bucket.name} balance changed since this overflow was created. "
                "Please cancel and re-log the expense."
            ),
        )

    seen_ids: set[str] = set()
    fallback_pairs: list[tuple[Bucket, int]] = []
    fallback_sum = 0
    for item in payload.fallback_allocations:
        if item.bucket_id == primary_bucket.id:
            raise HTTPException(
                status_code=400,
                detail="Primary bucket cannot be chosen as its own fallback.",
            )
        if item.bucket_id in seen_ids:
            raise HTTPException(status_code=400, detail="Duplicate fallback bucket_id.")
        seen_ids.add(item.bucket_id)

        fb_bucket = db.get(Bucket, item.bucket_id)
        if not fb_bucket or fb_bucket.user_id != user_id or fb_bucket.is_archived:
            raise HTTPException(status_code=404, detail=f"Bucket {item.bucket_id} not found.")
        paise = rupees_to_paise(item.amount_rupees)
        if fb_bucket.balance_paise < paise:
            raise HTTPException(
                status_code=400,
                detail=(
                    f"{fb_bucket.name} only has {format_inr(fb_bucket.balance_paise)} "
                    f"available, cannot deduct {format_inr(paise)}."
                ),
            )
        fallback_sum += paise
        fallback_pairs.append((fb_bucket, paise))

    if fallback_sum != pending.shortfall_paise:
        raise HTTPException(
            status_code=400,
            detail=(
                f"Fallback deductions ({format_inr(fallback_sum)}) must equal "
                f"shortfall ({format_inr(pending.shortfall_paise)})."
            ),
        )

    affected_buckets: list[Bucket] = []
    if pending.primary_available_paise > 0:
        primary_bucket.balance_paise -= pending.primary_available_paise
        db.add(
            LedgerEntry(
                user_id=user_id,
                bucket_id=primary_bucket.id,
                entry_type=LedgerEntryType.DEBIT,
                delta_paise=-pending.primary_available_paise,
                balance_after_paise=primary_bucket.balance_paise,
                expense_id=expense.id,
                note=f"{expense.description} (partial from {primary_bucket.name})",
            )
        )
        affected_buckets.append(primary_bucket)

    for fb_bucket, paise in fallback_pairs:
        fb_bucket.balance_paise -= paise
        db.add(
            LedgerEntry(
                user_id=user_id,
                bucket_id=fb_bucket.id,
                entry_type=LedgerEntryType.FALLBACK_DEBIT,
                delta_paise=-paise,
                balance_after_paise=fb_bucket.balance_paise,
                expense_id=expense.id,
                note=f"{expense.description} (overflow from {primary_bucket.name})",
            )
        )
        affected_buckets.append(fb_bucket)

    expense.status = ExpenseStatus.COMMITTED
    pending.status = "RESOLVED"
    pending.resolved_at = datetime.now(timezone.utc)
    db.commit()

    warnings: list[BucketWarningOut] = []
    for b in affected_buckets:
        db.refresh(b)
        w = _build_warning(b)
        if w:
            warnings.append(w)

    db.refresh(expense)
    from app.memory import pattern_store

    pattern_store.index_expense_memory(db, expense, primary_bucket.name, user_id=user_id)
    all_buckets = list_buckets(db, user_id)
    fb_names = ", ".join(f"{b.name} ({format_inr(p)})" for b, p in fallback_pairs)
    return ResolveOverflowResponse(
        status="COMMITTED",
        expense=ExpenseOut(
            id=expense.id,
            description=expense.description,
            merchant=expense.merchant,
            category_hint=expense.category_hint,
            amount_rupees=paise_to_rupees(expense.amount_paise),
            primary_bucket_id=primary_bucket.id,
            primary_bucket_name=primary_bucket.name,
            status=expense.status,
            incurred_at=expense.incurred_at,
            created_at=expense.created_at,
        ),
        message=(
            f"Committed '{expense.description}' ({format_inr(expense.amount_paise)}). "
            f"Covered shortfall via {fb_names}."
        ),
        warnings=warnings,
        buckets=[to_bucket_out(b) for b in all_buckets],
    )


def revert_expense(db: Session, expense_id: str, user_id: str) -> RevertExpenseResponse:
    """Compensate a committed expense by writing REVERSAL ledger entries to all affected buckets."""
    expense = db.get(Expense, expense_id)
    if not expense or expense.user_id != user_id:
        raise HTTPException(status_code=404, detail="Expense not found.")
    if expense.status == ExpenseStatus.REVERSED:
        raise HTTPException(status_code=409, detail="Expense has already been reverted.")
    if expense.status != ExpenseStatus.COMMITTED:
        raise HTTPException(
            status_code=409,
            detail=f"Only committed expenses can be reverted (current status: {expense.status.value}).",
        )

    primary_bucket = db.get(Bucket, expense.primary_bucket_id)
    if not primary_bucket:
        raise HTTPException(status_code=404, detail="Primary bucket not found.")

    if expense.payment_mode == "cash":
        all_buckets_out = [to_bucket_out(b) for b in list_buckets(db, user_id)]
        return cash_service.revert_cash_expense(
            db, expense, primary_bucket, all_buckets_out
        )

    debit_entries = list(
        db.scalars(
            select(LedgerEntry).where(
                LedgerEntry.expense_id == expense.id,
                LedgerEntry.entry_type.in_(
                    [LedgerEntryType.DEBIT, LedgerEntryType.FALLBACK_DEBIT]
                ),
            )
        ).all()
    )
    if not debit_entries:
        raise HTTPException(
            status_code=409, detail="No debit ledger entries found for this expense."
        )

    restored_parts: list[str] = []
    for entry in debit_entries:
        credit_paise = -entry.delta_paise
        if credit_paise <= 0:
            continue
        b = db.get(Bucket, entry.bucket_id)
        if not b:
            continue
        b.balance_paise += credit_paise
        db.add(
            LedgerEntry(
                user_id=user_id,
                bucket_id=b.id,
                entry_type=LedgerEntryType.REVERSAL,
                delta_paise=credit_paise,
                balance_after_paise=b.balance_paise,
                expense_id=expense.id,
                note=f"Reverted: {expense.description}",
            )
        )
        restored_parts.append(f"{format_inr(credit_paise)} -> {b.name}")

    expense.status = ExpenseStatus.REVERSED
    db.commit()
    db.refresh(expense)
    from app.memory import pattern_store

    pattern_store.remove_expense_memory(db, expense.id)
    all_buckets = list_buckets(db, user_id)
    restored_summary = ", ".join(restored_parts)
    return RevertExpenseResponse(
        status="REVERSED",
        expense=ExpenseOut(
            id=expense.id,
            description=expense.description,
            merchant=expense.merchant,
            category_hint=expense.category_hint,
            amount_rupees=paise_to_rupees(expense.amount_paise),
            primary_bucket_id=primary_bucket.id,
            primary_bucket_name=primary_bucket.name,
            status=expense.status,
            incurred_at=expense.incurred_at,
            created_at=expense.created_at,
        ),
        message=(
            f"Reverted '{expense.description}' ({format_inr(expense.amount_paise)}). "
            f"Restored {restored_summary}."
        ),
        buckets=[to_bucket_out(b) for b in all_buckets],
    )


def transfer_between_buckets(
    db: Session, payload: TransferRequest, user_id: str
) -> list[BucketOut]:
    if payload.from_bucket_id == payload.to_bucket_id:
        raise HTTPException(status_code=400, detail="Source and target buckets must differ.")

    src = db.get(Bucket, payload.from_bucket_id)
    dst = db.get(Bucket, payload.to_bucket_id)
    if (
        not src
        or not dst
        or src.user_id != user_id
        or dst.user_id != user_id
        or src.is_archived
        or dst.is_archived
    ):
        raise HTTPException(status_code=404, detail="Source or destination bucket not found.")

    paise = rupees_to_paise(payload.amount_rupees)
    if src.balance_paise < paise:
        raise HTTPException(
            status_code=400,
            detail=f"{src.name} only has {format_inr(src.balance_paise)} available.",
        )

    src.balance_paise -= paise
    dst.balance_paise += paise
    db.add(
        LedgerEntry(
            user_id=user_id,
            bucket_id=src.id,
            entry_type=LedgerEntryType.TRANSFER_OUT,
            delta_paise=-paise,
            balance_after_paise=src.balance_paise,
            note=f"Transfer to {dst.name}: {payload.note}",
        )
    )
    db.add(
        LedgerEntry(
            user_id=user_id,
            bucket_id=dst.id,
            entry_type=LedgerEntryType.TRANSFER_IN,
            delta_paise=paise,
            balance_after_paise=dst.balance_paise,
            note=f"Transfer from {src.name}: {payload.note}",
        )
    )
    db.commit()
    buckets = list_buckets(db, user_id)
    return [to_bucket_out(b) for b in buckets]


def list_expenses(db: Session, user_id: str, limit: int = 50) -> list[ExpenseOut]:
    stmt = (
        select(Expense, Bucket.name, CashLot.source)
        .join(Bucket, Expense.primary_bucket_id == Bucket.id)
        .outerjoin(CashLot, Expense.cash_lot_id == CashLot.id)
        .where(Expense.user_id == user_id)
        .order_by(desc(Expense.created_at))
        .limit(limit)
    )
    rows = db.execute(stmt).all()
    return [
        ExpenseOut(
            id=exp.id,
            description=exp.description,
            merchant=exp.merchant,
            category_hint=exp.category_hint,
            amount_rupees=paise_to_rupees(exp.amount_paise),
            primary_bucket_id=exp.primary_bucket_id,
            primary_bucket_name=bucket_name,
            payment_mode="cash" if exp.payment_mode == "cash" else "bucket",
            cash_source_label=cash_source,
            status=exp.status,
            incurred_at=exp.incurred_at,
            created_at=exp.created_at,
        )
        for exp, bucket_name, cash_source in rows
    ]


def list_pending_overflows(db: Session, user_id: str) -> list[PendingOverflowOut]:
    buckets = list_buckets(db, user_id)
    bucket_map = {b.id: b for b in buckets}
    stmt = (
        select(PendingOverflow, Expense)
        .join(Expense, PendingOverflow.expense_id == Expense.id)
        .where(PendingOverflow.user_id == user_id, PendingOverflow.status == "PENDING")
        .order_by(desc(PendingOverflow.created_at))
    )
    rows = db.execute(stmt).all()
    result: list[PendingOverflowOut] = []
    for pending, exp in rows:
        primary = bucket_map[pending.primary_bucket_id]
        result.append(
            PendingOverflowOut(
                pending_overflow_id=pending.id,
                expense_id=exp.id,
                description=exp.description,
                amount_rupees=paise_to_rupees(exp.amount_paise),
                primary_bucket_id=primary.id,
                primary_bucket_name=primary.name,
                primary_available_rupees=paise_to_rupees(pending.primary_available_paise),
                shortfall_rupees=paise_to_rupees(pending.shortfall_paise),
                suggested_fallbacks=_rank_fallback_options(
                    buckets, primary.id, pending.shortfall_paise
                ),
                created_at=pending.created_at,
            )
        )
    return result


def list_ledger_entries(db: Session, user_id: str, limit: int = 50) -> list[LedgerEntryOut]:
    stmt = (
        select(LedgerEntry, Bucket.name)
        .join(Bucket, LedgerEntry.bucket_id == Bucket.id)
        .where(LedgerEntry.user_id == user_id)
        .order_by(desc(LedgerEntry.created_at))
        .limit(limit)
    )
    rows = db.execute(stmt).all()
    return [
        LedgerEntryOut(
            id=entry.id,
            bucket_id=entry.bucket_id,
            bucket_name=bucket_name,
            entry_type=entry.entry_type,
            delta_rupees=paise_to_rupees(entry.delta_paise),
            balance_after_rupees=paise_to_rupees(entry.balance_after_paise),
            note=entry.note,
            created_at=entry.created_at,
        )
        for entry, bucket_name in rows
    ]


def get_dashboard_summary(db: Session, user_id: str) -> DashboardSummaryOut:
    buckets = list_buckets(db, user_id)
    if not buckets:
        any_bucket_count = db.scalar(
            select(func.count(Bucket.id)).where(Bucket.user_id == user_id)
        )
        if not any_bucket_count:
            from app.services.seed_service import seed_default_buckets

            buckets = seed_default_buckets(db, user_id, include_sample_goal=False)
    total_allocated = sum(b.allocated_paise for b in buckets)
    total_balance = sum(b.balance_paise for b in buckets)
    total_spent = max(0, total_allocated - total_balance)
    pending = list_pending_overflows(db, user_id)
    expenses = list_expenses(db, user_id, limit=25)
    cash_lots = cash_service.list_cash_lots(db, user_id, include_empty=True)
    total_cash = cash_service.total_cash_paise(db, user_id)
    return DashboardSummaryOut(
        total_allocated_rupees=paise_to_rupees(total_allocated),
        total_balance_rupees=paise_to_rupees(total_balance),
        total_spent_rupees=paise_to_rupees(total_spent),
        total_cash_rupees=paise_to_rupees(total_cash),
        buckets=[to_bucket_out(b) for b in buckets],
        cash_lots=cash_lots,
        pending_overflows=pending,
        recent_expenses=expenses,
    )


def get_dashboard_analytics(
    db: Session, user_id: str, days: int = 14
) -> DashboardAnalyticsOut:
    """Compute exact per-day spend series and bucket burn breakdown for charts."""
    today = datetime.now(timezone.utc).date()
    start_date = today - timedelta(days=days - 1)
    start_dt = datetime.combine(start_date, datetime.min.time(), tzinfo=timezone.utc)

    committed = list(
        db.scalars(
            select(Expense).where(
                Expense.user_id == user_id,
                Expense.status == ExpenseStatus.COMMITTED,
                Expense.incurred_at >= start_dt,
            )
        ).all()
    )

    daily_paise: dict = {}
    daily_counts: dict = {}
    for offset in range(days):
        d = start_date + timedelta(days=offset)
        daily_paise[d] = 0
        daily_counts[d] = 0

    for exp in committed:
        exp_date = exp.incurred_at.date()
        if exp_date in daily_paise:
            daily_paise[exp_date] += exp.amount_paise
            daily_counts[exp_date] += 1

    series: list[DailySpendPointOut] = []
    peak_day_label: str | None = None
    peak_paise = 0
    total_period_paise = 0

    for offset in range(days):
        d = start_date + timedelta(days=offset)
        paise = daily_paise[d]
        total_period_paise += paise
        label = d.strftime("%d %b")
        if paise > peak_paise:
            peak_paise = paise
            peak_day_label = label
        series.append(
            DailySpendPointOut(
                date=d.isoformat(),
                label=label,
                spent_rupees=paise_to_rupees(paise),
                expense_count=daily_counts[d],
                is_weekend=d.weekday() >= 5,
            )
        )

    avg_paise = total_period_paise // days if days > 0 else 0
    today_paise = daily_paise.get(today, 0)

    buckets = list_buckets(db, user_id)
    total_spent_all_paise = sum(
        max(0, b.allocated_paise - b.balance_paise) for b in buckets
    )
    bucket_spend = [
        BucketSpendOut(
            bucket_id=b.id,
            bucket_name=b.name,
            spent_rupees=paise_to_rupees(max(0, b.allocated_paise - b.balance_paise)),
            allocated_rupees=paise_to_rupees(b.allocated_paise),
            share_pct=round(
                (max(0, b.allocated_paise - b.balance_paise) / total_spent_all_paise)
                * 100.0,
                1,
            )
            if total_spent_all_paise > 0
            else 0.0,
        )
        for b in buckets
        if not b.is_hidden
    ]
    bucket_spend.sort(key=lambda item: -item.spent_rupees)

    return DashboardAnalyticsOut(
        days=days,
        total_period_spent_rupees=paise_to_rupees(total_period_paise),
        avg_daily_spend_rupees=paise_to_rupees(avg_paise),
        today_spent_rupees=paise_to_rupees(today_paise),
        peak_day_label=peak_day_label,
        peak_day_rupees=paise_to_rupees(peak_paise),
        daily_series=series,
        bucket_spend=bucket_spend,
    )


def verify_ledger_invariants(db: Session, user_id: str | None = None) -> bool:
    """Verify every bucket's balance equals the exact sum of its immutable ledger entries."""
    stmt = select(Bucket)
    if user_id:
        stmt = stmt.where(Bucket.user_id == user_id)
    buckets = list(db.scalars(stmt).all())
    for bucket in buckets:
        if bucket.balance_paise < 0:
            raise AssertionError(f"Negative balance detected in {bucket.name}")
        entry_sum = db.scalar(
            select(func.coalesce(func.sum(LedgerEntry.delta_paise), 0)).where(
                LedgerEntry.bucket_id == bucket.id
            )
        )
        if int(entry_sum or 0) != bucket.balance_paise:
            raise AssertionError(
                f"Ledger mismatch for {bucket.name}: sum={entry_sum} vs balance={bucket.balance_paise}"
            )
    return cash_service.verify_cash_invariants(db, user_id=user_id)
