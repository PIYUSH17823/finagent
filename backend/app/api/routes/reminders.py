from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.user import User
from app.services import reminder_service
from app.services.reminder_service import ReminderStatusOut, ReminderUpdateIn

router = APIRouter(prefix="/reminders", tags=["Daily Reminders"])


@router.get("/status", response_model=ReminderStatusOut)
def get_reminder_status(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ReminderStatusOut:
    return reminder_service.get_reminder_status(db, current_user.id)


@router.put("/preferences", response_model=ReminderStatusOut)
def update_reminder_preferences(
    payload: ReminderUpdateIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ReminderStatusOut:
    try:
        return reminder_service.update_reminder_preferences(db, payload, current_user.id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/dismiss", response_model=ReminderStatusOut)
def dismiss_today_reminder(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ReminderStatusOut:
    return reminder_service.mark_checked_in_today(db, current_user.id)
