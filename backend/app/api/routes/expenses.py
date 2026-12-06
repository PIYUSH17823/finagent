from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.schemas.ledger import (
    ExpenseCreateRequest,
    ExpenseCreateResponse,
    ExpenseOut,
    PendingOverflowOut,
    ResolveOverflowRequest,
    ResolveOverflowResponse,
    RevertExpenseResponse,
)
from app.services import ledger_service

router = APIRouter(prefix="/expenses", tags=["Expenses"])


@router.get("", response_model=list[ExpenseOut])
def list_expenses(
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> list[ExpenseOut]:
    return ledger_service.list_expenses(db, limit=limit)


@router.post("", response_model=ExpenseCreateResponse, status_code=status.HTTP_201_CREATED)
def create_expense(
    payload: ExpenseCreateRequest, db: Session = Depends(get_db)
) -> ExpenseCreateResponse:
    return ledger_service.record_expense(db, payload)


@router.get("/pending-overflows", response_model=list[PendingOverflowOut])
def list_pending_overflows(db: Session = Depends(get_db)) -> list[PendingOverflowOut]:
    return ledger_service.list_pending_overflows(db)


@router.post("/pending-overflows/{pending_id}/resolve", response_model=ResolveOverflowResponse)
def resolve_overflow(
    pending_id: str,
    payload: ResolveOverflowRequest,
    db: Session = Depends(get_db),
) -> ResolveOverflowResponse:
    return ledger_service.resolve_overflow(db, pending_id, payload)


@router.post("/{expense_id}/revert", response_model=RevertExpenseResponse)
def revert_expense(
    expense_id: str,
    db: Session = Depends(get_db),
) -> RevertExpenseResponse:
    return ledger_service.revert_expense(db, expense_id)
