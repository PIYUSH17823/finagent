from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.memory import pattern_store
from app.models.user import User
from app.schemas.insights import CoachingReportOut, MemoryMatchOut
from app.services import analytics_service

router = APIRouter(prefix="/insights", tags=["Pattern Insights & Memory"])


@router.get("", response_model=CoachingReportOut)
def get_coaching_insights(
    days: int = Query(default=30, ge=7, le=180),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> CoachingReportOut:
    return analytics_service.build_coaching_report(db, current_user.id, period_days=days)


@router.get("/memory", response_model=list[MemoryMatchOut])
def search_spending_memory(
    q: str = Query(..., min_length=1, max_length=200),
    limit: int = Query(default=5, ge=1, le=20),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[MemoryMatchOut]:
    return pattern_store.search_similar_memories(
        db, q, user_id=current_user.id, top_k=limit
    )
