from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.user import User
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
    current_user: User = Depends(get_current_user),
) -> list[ExpenseOut]:
    return ledger_service.list_expenses(db, current_user.id, limit=limit)


@router.post("", response_model=ExpenseCreateResponse, status_code=status.HTTP_201_CREATED)
def create_expense(
    payload: ExpenseCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ExpenseCreateResponse:
    return ledger_service.record_expense(db, payload, current_user.id)


@router.get("/pending-overflows", response_model=list[PendingOverflowOut])
def list_pending_overflows(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[PendingOverflowOut]:
    return ledger_service.list_pending_overflows(db, current_user.id)


@router.post("/pending-overflows/{pending_id}/resolve", response_model=ResolveOverflowResponse)
def resolve_overflow(
    pending_id: str,
    payload: ResolveOverflowRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ResolveOverflowResponse:
    return ledger_service.resolve_overflow(db, pending_id, payload, current_user.id)


@router.post("/{expense_id}/revert", response_model=RevertExpenseResponse)
def revert_expense(
    expense_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> RevertExpenseResponse:
    return ledger_service.revert_expense(db, expense_id, current_user.id)
