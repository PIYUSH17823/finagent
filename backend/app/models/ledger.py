import enum
import uuid
from datetime import date, datetime, timezone

from sqlalchemy import (
    BigInteger,
    Boolean,
    Date,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _uuid() -> str:
    return str(uuid.uuid4())


class BucketKind(str, enum.Enum):
    """Classification of budget buckets to guide allocation and overflow safety."""

    FIXED_OBLIGATION = "fixed_obligation"
    FLEXIBLE = "flexible"
    INVESTMENT = "investment"
    GOAL = "goal"


class ExpenseStatus(str, enum.Enum):
    """Lifecycle of an expense entry."""

    COMMITTED = "committed"
    AWAITING_FALLBACK = "awaiting_fallback"
    CANCELLED = "cancelled"
    REVERSED = "reversed"


class LedgerEntryType(str, enum.Enum):
    """Immutable audit entry types for bucket balance changes."""

    ALLOCATION = "allocation"
    DEBIT = "debit"
    FALLBACK_DEBIT = "fallback_debit"
    TRANSFER_OUT = "transfer_out"
    TRANSFER_IN = "transfer_in"
    REVERSAL = "reversal"


class CashEntryType(str, enum.Enum):
    """Immutable audit entry types for physical cash lots."""

    RECEIPT = "receipt"
    SPEND = "spend"
    REVERSAL = "reversal"


class Bucket(Base):
    """An allocation bucket (e.g. Parents, Fuel, Normal Expense, Ring for GF)."""

    __tablename__ = "buckets"
    __table_args__ = (
        UniqueConstraint("user_id", "name", name="uq_bucket_user_name"),
        UniqueConstraint("user_id", "slug", name="uq_bucket_user_slug"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id"), nullable=True, index=True
    )
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    slug: Mapped[str] = mapped_column(String(100), index=True, nullable=False)
    kind: Mapped[BucketKind] = mapped_column(
        Enum(BucketKind), nullable=False, default=BucketKind.FLEXIBLE
    )
    allocated_paise: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    balance_paise: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    low_threshold_pct: Mapped[int] = mapped_column(Integer, nullable=False, default=20)
    default_split_pct: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    is_protected: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_hidden: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_archived: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    goal_target_paise: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    goal_deadline: Mapped[date | None] = mapped_column(Date, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow
    )

    ledger_entries: Mapped[list["LedgerEntry"]] = relationship(back_populates="bucket")


class IncomeEvent(Base):
    """Represents a salary or side-income deposit allocated across buckets."""

    __tablename__ = "income_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id"), nullable=True, index=True
    )
    source: Mapped[str] = mapped_column(String(120), nullable=False)
    total_paise: Mapped[int] = mapped_column(BigInteger, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class Expense(Base):
    """Represents a user expense tied to a primary bucket."""

    __tablename__ = "expenses"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id"), nullable=True, index=True
    )
    description: Mapped[str] = mapped_column(String(255), nullable=False)
    merchant: Mapped[str | None] = mapped_column(String(120), nullable=True)
    category_hint: Mapped[str | None] = mapped_column(String(80), nullable=True)
    amount_paise: Mapped[int] = mapped_column(BigInteger, nullable=False)
    primary_bucket_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("buckets.id"), nullable=False, index=True
    )
    payment_mode: Mapped[str] = mapped_column(String(20), nullable=False, default="bucket")
    cash_lot_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("cash_lots.id"), nullable=True
    )
    status: Mapped[ExpenseStatus] = mapped_column(
        Enum(ExpenseStatus), nullable=False, default=ExpenseStatus.COMMITTED
    )
    incurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    pending_overflow: Mapped["PendingOverflow | None"] = relationship(
        back_populates="expense", uselist=False
    )


class CashLot(Base):
    """Traceable physical cash inflow from a person, gift, or ATM withdrawal."""

    __tablename__ = "cash_lots"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id"), nullable=True, index=True
    )
    source: Mapped[str] = mapped_column(String(120), nullable=False)
    purpose: Mapped[str | None] = mapped_column(String(255), nullable=True)
    initial_paise: Mapped[int] = mapped_column(BigInteger, nullable=False)
    remaining_paise: Mapped[int] = mapped_column(BigInteger, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    entries: Mapped[list["CashLedgerEntry"]] = relationship(back_populates="cash_lot")


class CashLedgerEntry(Base):
    """Immutable audit trail showing exactly where each rupee of a CashLot went."""

    __tablename__ = "cash_ledger_entries"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id"), nullable=True, index=True
    )
    cash_lot_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("cash_lots.id"), nullable=False, index=True
    )
    entry_type: Mapped[CashEntryType] = mapped_column(Enum(CashEntryType), nullable=False)
    delta_paise: Mapped[int] = mapped_column(BigInteger, nullable=False)
    balance_after_paise: Mapped[int] = mapped_column(BigInteger, nullable=False)
    expense_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("expenses.id"), nullable=True, index=True
    )
    note: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    cash_lot: Mapped["CashLot"] = relationship(back_populates="entries")


class LedgerEntry(Base):
    """Immutable audit log of every paise entering or leaving a bucket."""

    __tablename__ = "ledger_entries"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id"), nullable=True, index=True
    )
    bucket_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("buckets.id"), nullable=False, index=True
    )
    entry_type: Mapped[LedgerEntryType] = mapped_column(Enum(LedgerEntryType), nullable=False)
    delta_paise: Mapped[int] = mapped_column(BigInteger, nullable=False)
    balance_after_paise: Mapped[int] = mapped_column(BigInteger, nullable=False)
    income_event_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("income_events.id"), nullable=True
    )
    expense_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("expenses.id"), nullable=True
    )
    note: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    bucket: Mapped["Bucket"] = relationship(back_populates="ledger_entries")


class PendingOverflow(Base):
    """HITL checkpoint created when an expense exceeds its primary bucket's balance."""

    __tablename__ = "pending_overflows"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id"), nullable=True, index=True
    )
    expense_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("expenses.id"), unique=True, nullable=False
    )
    primary_bucket_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("buckets.id"), nullable=False
    )
    primary_available_paise: Mapped[int] = mapped_column(BigInteger, nullable=False)
    shortfall_paise: Mapped[int] = mapped_column(BigInteger, nullable=False)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="PENDING")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    expense: Mapped["Expense"] = relationship(back_populates="pending_overflow")
