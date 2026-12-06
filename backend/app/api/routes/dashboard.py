from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.user import User
from app.schemas.ledger import (
    DashboardAnalyticsOut,
    DashboardSummaryOut,
    LedgerEntryOut,
)
from app.services import ledger_service

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get("/summary", response_model=DashboardSummaryOut)
def get_dashboard_summary(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> DashboardSummaryOut:
    return ledger_service.get_dashboard_summary(db, current_user.id)


@router.get("/analytics", response_model=DashboardAnalyticsOut)
def get_dashboard_analytics(
    days: int = Query(default=14, ge=7, le=90),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> DashboardAnalyticsOut:
    return ledger_service.get_dashboard_analytics(db, current_user.id, days=days)


@router.get("/ledger", response_model=list[LedgerEntryOut])
def get_ledger_entries(
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[LedgerEntryOut]:
    return ledger_service.list_ledger_entries(db, current_user.id, limit=limit)
