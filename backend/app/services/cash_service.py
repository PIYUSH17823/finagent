from fastapi import HTTPException
from sqlalchemy import asc, desc, func, select
from sqlalchemy.orm import Session

from app.core.money import format_inr, paise_to_rupees, rupees_to_paise
from app.models.ledger import (
    Bucket,
    CashEntryType,
    CashLedgerEntry,
    CashLot,
    Expense,
    ExpenseStatus,
)
from app.schemas.ledger import (
    CashLotOut,
    CashReceiveRequest,
    CashUsageItemOut,
    ExpenseCreateRequest,
    ExpenseCreateResponse,
    ExpenseOut,
    RevertExpenseResponse,
)


def _lot_to_out(db: Session, lot: CashLot) -> CashLotOut:
    stmt = (
        select(CashLedgerEntry, Expense, Bucket.name)
        .outerjoin(Expense, CashLedgerEntry.expense_id == Expense.id)
        .outerjoin(Bucket, Expense.primary_bucket_id == Bucket.id)
        .where(
            CashLedgerEntry.cash_lot_id == lot.id,
            CashLedgerEntry.entry_type == CashEntryType.SPEND,
        )
        .order_by(desc(CashLedgerEntry.created_at))
    )
    rows = db.execute(stmt).all()
    usages = [
        CashUsageItemOut(
            entry_id=entry.id,
            expense_id=entry.expense_id,
            description=exp.description if exp else entry.note,
            category_name=bucket_name,
            amount_rupees=paise_to_rupees(abs(entry.delta_paise)),
            balance_after_rupees=paise_to_rupees(entry.balance_after_paise),
            status=exp.status.value if exp else "committed",
            created_at=entry.created_at,
        )
        for entry, exp, bucket_name in rows
    ]
    spent_paise = max(0, lot.initial_paise - lot.remaining_paise)
    rem_pct = (
        round((lot.remaining_paise / lot.initial_paise) * 100.0, 1)
        if lot.initial_paise > 0
        else 0.0
    )
    return CashLotOut(
        id=lot.id,
        source=lot.source,
        purpose=lot.purpose,
        initial_rupees=paise_to_rupees(lot.initial_paise),
        remaining_rupees=paise_to_rupees(lot.remaining_paise),
        spent_rupees=paise_to_rupees(spent_paise),
        remaining_pct=rem_pct,
        created_at=lot.created_at,
        usages=usages,
    )


def receive_cash(db: Session, payload: CashReceiveRequest, user_id: str) -> CashLotOut:
    """Create a traceable physical CashLot and write an immutable RECEIPT entry."""
    amount_paise = rupees_to_paise(payload.amount_rupees)
    lot = CashLot(
        user_id=user_id,
        source=payload.source.strip(),
        purpose=payload.purpose.strip() if payload.purpose else None,
        initial_paise=amount_paise,
        remaining_paise=amount_paise,
    )
    db.add(lot)
    db.flush()

    db.add(
        CashLedgerEntry(
            user_id=user_id,
            cash_lot_id=lot.id,
            entry_type=CashEntryType.RECEIPT,
            delta_paise=amount_paise,
            balance_after_paise=lot.remaining_paise,
            note=f"Cash received from {lot.source}",
        )
    )
    db.commit()
    db.refresh(lot)
    return _lot_to_out(db, lot)


def list_cash_lots(db: Session, user_id: str, include_empty: bool = True) -> list[CashLotOut]:
    stmt = select(CashLot).where(CashLot.user_id == user_id).order_by(desc(CashLot.created_at))
    if not include_empty:
        stmt = stmt.where(CashLot.remaining_paise > 0)
    lots = list(db.scalars(stmt).all())
    return [_lot_to_out(db, lot) for lot in lots]


def total_cash_paise(db: Session, user_id: str) -> int:
    val = db.scalar(
        select(func.coalesce(func.sum(CashLot.remaining_paise), 0)).where(
            CashLot.user_id == user_id
        )
    )
    return int(val or 0)


def _resolve_target_lot(
    db: Session, user_id: str, cash_lot_id: str | None, source_hint: str | None
) -> CashLot | None:
    if cash_lot_id:
        lot = db.get(CashLot, cash_lot_id)
        if not lot or lot.user_id != user_id:
            raise HTTPException(status_code=404, detail="Selected cash lot not found.")
        return lot
    if source_hint:
        hint = source_hint.strip().lower()
        active_lots = list(
            db.scalars(
                select(CashLot)
                .where(CashLot.user_id == user_id, CashLot.remaining_paise > 0)
                .order_by(asc(CashLot.created_at))
            ).all()
        )
        for lot in active_lots:
            if hint in lot.source.lower():
                return lot
        raise HTTPException(
            status_code=400,
            detail=f"No active cash lot found matching '{source_hint}'.",
        )
    return None


def record_cash_expense(
    db: Session, payload: ExpenseCreateRequest, category_bucket: Bucket, user_id: str
) -> ExpenseCreateResponse:
    """Deduct a physical cash expense via named CashLot or FIFO without touching salary buckets."""
    amount_paise = rupees_to_paise(payload.amount_rupees)
    explicit_lot = _resolve_target_lot(
        db, user_id, payload.cash_lot_id, payload.cash_source_hint
    )

    deductions: list[tuple[CashLot, int]] = []
    if explicit_lot is not None:
        if explicit_lot.remaining_paise < amount_paise:
            raise HTTPException(
                status_code=400,
                detail=(
                    f"Cash from {explicit_lot.source} only has "
                    f"{format_inr(explicit_lot.remaining_paise)} left "
                    f"(cannot cover {format_inr(amount_paise)})."
                ),
            )
        deductions.append((explicit_lot, amount_paise))
    else:
        fifo_lots = list(
            db.scalars(
                select(CashLot)
                .where(CashLot.user_id == user_id, CashLot.remaining_paise > 0)
                .order_by(asc(CashLot.created_at))
            ).all()
        )
        total_avail = sum(l.remaining_paise for l in fifo_lots)
        if total_avail < amount_paise:
            raise HTTPException(
                status_code=400,
                detail=(
                    f"Only {format_inr(total_avail)} cash in hand across active lots "
                    f"(cannot cover {format_inr(amount_paise)}). Receive cash first or pay via bucket."
                ),
            )
        needed = amount_paise
        for lot in fifo_lots:
            if needed <= 0:
                break
            take = min(lot.remaining_paise, needed)
            deductions.append((lot, take))
            needed -= take

    primary_lot = deductions[0][0]
    expense = Expense(
        user_id=user_id,
        description=payload.description.strip(),
        merchant=payload.merchant.strip() if payload.merchant else None,
        category_hint=payload.category_hint.strip() if payload.category_hint else None,
        amount_paise=amount_paise,
        primary_bucket_id=category_bucket.id,
        payment_mode="cash",
        cash_lot_id=primary_lot.id,
        status=ExpenseStatus.COMMITTED,
    )
    db.add(expense)
    db.flush()

    source_parts: list[str] = []
    for lot, take_paise in deductions:
        lot.remaining_paise -= take_paise
        db.add(
            CashLedgerEntry(
                user_id=user_id,
                cash_lot_id=lot.id,
                entry_type=CashEntryType.SPEND,
                delta_paise=-take_paise,
                balance_after_paise=lot.remaining_paise,
                expense_id=expense.id,
                note=f"{expense.description} [{category_bucket.name}]",
            )
        )
        source_parts.append(
            f"{lot.source} ({format_inr(lot.remaining_paise)} cash left)"
        )

    db.commit()
    db.refresh(expense)

    from app.memory import pattern_store

    pattern_store.index_expense_memory(db, expense, category_bucket.name, user_id=user_id)

    source_label = ", ".join(l.source for l, _ in deductions)
    message = (
        f"Paid {format_inr(amount_paise)} in cash for '{expense.description}' "
        f"(tagged {category_bucket.name}; deducted from {', '.join(source_parts)}). "
        "Salary buckets unchanged."
    )
    return ExpenseCreateResponse(
        status="COMMITTED",
        expense=ExpenseOut(
            id=expense.id,
            description=expense.description,
            merchant=expense.merchant,
            category_hint=expense.category_hint,
            amount_rupees=paise_to_rupees(expense.amount_paise),
            primary_bucket_id=category_bucket.id,
            primary_bucket_name=category_bucket.name,
            payment_mode="cash",
            cash_source_label=source_label,
            status=expense.status,
            incurred_at=expense.incurred_at,
            created_at=expense.created_at,
        ),
        message=message,
        warnings=[],
    )


def revert_cash_expense(
    db: Session, expense: Expense, category_bucket: Bucket, all_buckets_out: list
) -> RevertExpenseResponse:
    """Restore exact paise back to every CashLot touched by a cash expense."""
    spend_entries = list(
        db.scalars(
            select(CashLedgerEntry).where(
                CashLedgerEntry.expense_id == expense.id,
                CashLedgerEntry.entry_type == CashEntryType.SPEND,
            )
        ).all()
    )
    if not spend_entries:
        raise HTTPException(
            status_code=409, detail="No cash spend entries found for this expense."
        )

    restored_parts: list[str] = []
    for entry in spend_entries:
        credit_paise = -entry.delta_paise
        lot = db.get(CashLot, entry.cash_lot_id)
        if not lot or credit_paise <= 0:
            continue
        lot.remaining_paise += credit_paise
        db.add(
            CashLedgerEntry(
                user_id=expense.user_id,
                cash_lot_id=lot.id,
                entry_type=CashEntryType.REVERSAL,
                delta_paise=credit_paise,
                balance_after_paise=lot.remaining_paise,
                expense_id=expense.id,
                note=f"Reverted cash spend: {expense.description}",
            )
        )
        restored_parts.append(f"{format_inr(credit_paise)} -> Cash from {lot.source}")

    expense.status = ExpenseStatus.REVERSED
    db.commit()
    db.refresh(expense)

    from app.memory import pattern_store

    pattern_store.remove_expense_memory(db, expense.id)

    return RevertExpenseResponse(
        status="REVERSED",
        expense=ExpenseOut(
            id=expense.id,
            description=expense.description,
            merchant=expense.merchant,
            category_hint=expense.category_hint,
            amount_rupees=paise_to_rupees(expense.amount_paise),
            primary_bucket_id=category_bucket.id,
            primary_bucket_name=category_bucket.name,
            payment_mode="cash",
            status=expense.status,
            incurred_at=expense.incurred_at,
            created_at=expense.created_at,
        ),
        message=(
            f"Reverted cash expense '{expense.description}' ({format_inr(expense.amount_paise)}). "
            f"Restored {', '.join(restored_parts)}."
        ),
        buckets=all_buckets_out,
    )


def verify_cash_invariants(db: Session, user_id: str | None = None) -> bool:
    """Verify every CashLot remaining balance equals exact sum of its CashLedgerEntry rows."""
    stmt = select(CashLot)
    if user_id:
        stmt = stmt.where(CashLot.user_id == user_id)
    lots = list(db.scalars(stmt).all())
    for lot in lots:
        if lot.remaining_paise < 0:
            raise AssertionError(f"Negative cash balance detected in {lot.source}")
        entry_sum = db.scalar(
            select(func.coalesce(func.sum(CashLedgerEntry.delta_paise), 0)).where(
                CashLedgerEntry.cash_lot_id == lot.id
            )
        )
        if int(entry_sum or 0) != lot.remaining_paise:
            raise AssertionError(
                f"Cash ledger mismatch for {lot.source}: sum={entry_sum} vs remaining={lot.remaining_paise}"
            )
    return True
