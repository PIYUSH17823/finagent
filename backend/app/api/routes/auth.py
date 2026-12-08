from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import (
    create_access_token,
    get_current_user,
    hash_password,
    verify_password,
)
from app.models.ledger import (
    Bucket,
    CashLedgerEntry,
    CashLot,
    Expense,
    IncomeEvent,
    LedgerEntry,
    PendingOverflow,
)
from app.models.memory import PatternMemory
from app.models.reminder import CheckInLog, ReminderPreference
from app.models.user import User
from app.services.seed_service import seed_default_buckets

router = APIRouter(prefix="/auth", tags=["Authentication"])


class RegisterRequest(BaseModel):
    email: str = Field(min_length=4, max_length=255)
    full_name: str = Field(min_length=2, max_length=120)
    password: str = Field(min_length=6, max_length=128)


class LoginRequest(BaseModel):
    email: str = Field(min_length=4, max_length=255)
    password: str = Field(min_length=1, max_length=128)


class UserOut(BaseModel):
    id: str
    email: str
    full_name: str


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


def _claim_legacy_rows_if_first_user(db: Session, user_id: str) -> bool:
    """Attach any pre-SaaS single-user rows (user_id IS NULL) to the first registered user."""
    unowned_buckets = db.scalar(
        select(func.count(Bucket.id)).where(Bucket.user_id.is_(None))
    )
    if not unowned_buckets:
        return False

    for model in (
        Bucket,
        IncomeEvent,
        Expense,
        CashLot,
        CashLedgerEntry,
        LedgerEntry,
        PendingOverflow,
        PatternMemory,
        ReminderPreference,
        CheckInLog,
    ):
        db.execute(
            update(model).where(model.user_id.is_(None)).values(user_id=user_id)
        )
    db.commit()
    return True


@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: Session = Depends(get_db)) -> AuthResponse:
    clean_email = payload.email.strip().lower()
    if "@" not in clean_email or "." not in clean_email.split("@")[-1]:
        raise HTTPException(status_code=400, detail="Please enter a valid email address.")

    existing = db.scalar(select(User).where(User.email == clean_email))
    if existing:
        raise HTTPException(
            status_code=409,
            detail="An account with this email already exists. Please sign in.",
        )

    is_first_user = (db.scalar(select(func.count(User.id))) or 0) == 0
    user = User(
        email=clean_email,
        full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password),
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    claimed = _claim_legacy_rows_if_first_user(db, user.id) if is_first_user else False
    if not claimed:
        seed_default_buckets(db, user.id)

    token = create_access_token(user.id, user.email)
    return AuthResponse(
        access_token=token,
        user=UserOut(id=user.id, email=user.email, full_name=user.full_name),
    )


@router.post("/login", response_model=AuthResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> AuthResponse:
    clean_email = payload.email.strip().lower()
    user = db.scalar(select(User).where(User.email == clean_email))
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    token = create_access_token(user.id, user.email)
    return AuthResponse(
        access_token=token,
        user=UserOut(id=user.id, email=user.email, full_name=user.full_name),
    )


@router.get("/me", response_model=UserOut)
def get_me(current_user: User = Depends(get_current_user)) -> UserOut:
    return UserOut(
        id=current_user.id,
        email=current_user.email,
        full_name=current_user.full_name,
    )


@router.post("/reset-data")
def reset_my_data(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict[str, str]:
    """Delete all financial data for the current user and restore clean ₹0 generic buckets."""
    for model in (
        PatternMemory,
        CheckInLog,
        ReminderPreference,
        PendingOverflow,
        LedgerEntry,
        CashLedgerEntry,
        Expense,
        CashLot,
        IncomeEvent,
        Bucket,
    ):
        db.execute(delete(model).where(model.user_id == current_user.id))
    db.commit()
    seed_default_buckets(db, current_user.id, include_sample_goal=False)
    return {
        "status": "RESET",
        "message": "Cleared all transactions, cash lots, goals, and memories. Started fresh with ₹0 generic buckets.",
    }
