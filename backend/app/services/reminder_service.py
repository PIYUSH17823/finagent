from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.ledger import Expense, ExpenseStatus
from app.models.reminder import CheckInLog, ReminderPreference


class ReminderStatusOut(BaseModel):
    enabled: bool
    reminder_time_hhmm: str
    timezone_name: str
    today_date: str
    expenses_logged_today: int
    due_now: bool
    checked_in_today: bool
    message: str


class ReminderUpdateIn(BaseModel):
    enabled: bool | None = None
    reminder_time_hhmm: str | None = Field(default=None, pattern=r"^\d{2}:\d{2}$")
    timezone_name: str | None = Field(default=None, min_length=2, max_length=64)


def _get_or_create_pref(db: Session) -> ReminderPreference:
    pref = db.scalar(select(ReminderPreference).limit(1))
    if pref:
        return pref
    pref = ReminderPreference()
    db.add(pref)
    db.commit()
    db.refresh(pref)
    return pref


_IST_FALLBACK = timezone(timedelta(hours=5, minutes=30))


def _local_now(tz_name: str) -> datetime:
    try:
        tz = ZoneInfo(tz_name)
    except Exception:
        try:
            tz = ZoneInfo("Asia/Kolkata")
        except Exception:
            tz = _IST_FALLBACK
    return datetime.now(tz)


def _expenses_today_count(db: Session, local_now: datetime) -> int:
    start_local = local_now.replace(hour=0, minute=0, second=0, microsecond=0)
    start_utc = start_local.astimezone(timezone.utc)
    count = db.scalar(
        select(func.count(Expense.id)).where(
            Expense.status == ExpenseStatus.COMMITTED,
            Expense.incurred_at >= start_utc,
        )
    )
    return int(count or 0)


def get_reminder_status(db: Session) -> ReminderStatusOut:
    pref = _get_or_create_pref(db)
    now_local = _local_now(pref.timezone_name)
    today_str = now_local.date().isoformat()
    logged_today = _expenses_today_count(db, now_local)
    checked_in_today = pref.last_checked_in_date == today_str

    hh, mm = map(int, pref.reminder_time_hhmm.split(":"))
    past_time = (now_local.hour, now_local.minute) >= (hh, mm)
    due_now = pref.enabled and past_time and logged_today == 0 and not checked_in_today

    if due_now:
        msg = (
            f"Daily check-in ({pref.reminder_time_hhmm}): you haven't logged any expenses today. "
            "Tap the JARVIS orb to speak today's spends, or dismiss if it was a zero-spend day!"
        )
    elif logged_today > 0:
        msg = f"Nice work — {logged_today} expense(s) logged today."
    elif checked_in_today:
        msg = "Today's check-in completed (zero-spend day marked)."
    else:
        msg = f"Daily reminder scheduled for {pref.reminder_time_hhmm} ({pref.timezone_name})."

    return ReminderStatusOut(
        enabled=pref.enabled,
        reminder_time_hhmm=pref.reminder_time_hhmm,
        timezone_name=pref.timezone_name,
        today_date=today_str,
        expenses_logged_today=logged_today,
        due_now=due_now,
        checked_in_today=checked_in_today,
        message=msg,
    )


def update_reminder_preferences(db: Session, payload: ReminderUpdateIn) -> ReminderStatusOut:
    pref = _get_or_create_pref(db)
    if payload.enabled is not None:
        pref.enabled = payload.enabled
    if payload.reminder_time_hhmm is not None:
        hh, mm = map(int, payload.reminder_time_hhmm.split(":"))
        if not (0 <= hh <= 23 and 0 <= mm <= 59):
            raise ValueError("Invalid HH:MM reminder time.")
        pref.reminder_time_hhmm = payload.reminder_time_hhmm
    if payload.timezone_name is not None:
        pref.timezone_name = payload.timezone_name
    db.commit()
    return get_reminder_status(db)


def mark_checked_in_today(db: Session, note: str = "User dismissed / zero-spend day") -> ReminderStatusOut:
    pref = _get_or_create_pref(db)
    now_local = _local_now(pref.timezone_name)
    today_str = now_local.date().isoformat()
    pref.last_checked_in_date = today_str
    logged_today = _expenses_today_count(db, now_local)
    db.add(
        CheckInLog(
            check_in_date=today_str,
            expenses_logged_count=logged_today,
            note=note,
        )
    )
    db.commit()
    return get_reminder_status(db)


def run_scheduler_tick(db: Session) -> bool:
    """Background tick that records when a scheduled reminder becomes due."""
    pref = _get_or_create_pref(db)
    if not pref.enabled:
        return False
    now_local = _local_now(pref.timezone_name)
    today_str = now_local.date().isoformat()
    if pref.last_triggered_date == today_str:
        return False
    hh, mm = map(int, pref.reminder_time_hhmm.split(":"))
    if (now_local.hour, now_local.minute) >= (hh, mm):
        pref.last_triggered_date = today_str
        logged_today = _expenses_today_count(db, now_local)
        db.add(
            CheckInLog(
                check_in_date=today_str,
                expenses_logged_count=logged_today,
                note="Scheduled daily reminder triggered",
            )
        )
        db.commit()
        return True
    return False
