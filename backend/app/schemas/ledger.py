from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.models.ledger import BucketKind, ExpenseStatus, LedgerEntryType


class BucketCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    kind: BucketKind = BucketKind.FLEXIBLE
    low_threshold_pct: int = Field(default=20, ge=0, le=95)
    default_split_pct: float = Field(default=0.0, ge=0.0, le=100.0)
    is_protected: bool = False
    is_hidden: bool = False
    goal_target_rupees: float | None = Field(default=None, gt=0)
    goal_deadline: date | None = None


class BucketUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    kind: BucketKind | None = None
    low_threshold_pct: int | None = Field(default=None, ge=0, le=95)
    default_split_pct: float | None = Field(default=None, ge=0.0, le=100.0)
    is_protected: bool | None = None
    is_hidden: bool | None = None
    goal_target_rupees: float | None = Field(default=None, gt=0)
    goal_deadline: date | None = None


class BucketOut(BaseModel):
    id: str
    name: str
    slug: str
    kind: BucketKind
    allocated_rupees: float
    balance_rupees: float
    spent_rupees: float
    remaining_pct: float
    warning_level: Literal["NONE", "LOW", "EMPTY"]
    low_threshold_pct: int
    default_split_pct: float
    is_protected: bool
    is_hidden: bool
    goal_target_rupees: float | None = None
    goal_progress_pct: float | None = None
    goal_deadline: date | None = None


class AllocationItem(BaseModel):
    bucket_id: str
    amount_rupees: float = Field(..., ge=0)


class IncomeAllocateRequest(BaseModel):
    source: str = Field(..., min_length=1, max_length=120, examples=["Monthly Salary"])
    total_rupees: float = Field(..., gt=0)
    notes: str | None = Field(default=None, max_length=500)
    allocations: list[AllocationItem] = Field(..., min_length=1)


class IncomeAllocateResponse(BaseModel):
    income_event_id: str
    source: str
    total_rupees: float
    buckets: list[BucketOut]
    message: str


class ExpenseCreateRequest(BaseModel):
    description: str = Field(..., min_length=1, max_length=255)
    amount_rupees: float = Field(..., gt=0)
    bucket_id: str
    merchant: str | None = Field(default=None, max_length=120)
    category_hint: str | None = Field(default=None, max_length=80)
    payment_mode: Literal["bucket", "cash"] = "bucket"
    cash_lot_id: str | None = None
    cash_source_hint: str | None = Field(default=None, max_length=120)


class FallbackOptionOut(BaseModel):
    bucket_id: str
    bucket_name: str
    kind: BucketKind
    available_rupees: float
    can_cover_full: bool
    is_protected: bool
    suggested_deduct_rupees: float


class BucketWarningOut(BaseModel):
    bucket_id: str
    bucket_name: str
    warning_level: Literal["NONE", "LOW", "EMPTY"]
    remaining_rupees: float
    remaining_pct: float
    message: str


class ExpenseOut(BaseModel):
    id: str
    description: str
    merchant: str | None
    category_hint: str | None
    amount_rupees: float
    primary_bucket_id: str
    primary_bucket_name: str
    payment_mode: Literal["bucket", "cash"] = "bucket"
    cash_source_label: str | None = None
    status: ExpenseStatus
    incurred_at: datetime
    created_at: datetime


class ExpenseCreateResponse(BaseModel):
    status: Literal["COMMITTED", "NEEDS_FALLBACK"]
    expense: ExpenseOut
    message: str
    warnings: list[BucketWarningOut] = Field(default_factory=list)
    pending_overflow_id: str | None = None
    primary_available_rupees: float | None = None
    shortfall_rupees: float | None = None
    suggested_fallbacks: list[FallbackOptionOut] = Field(default_factory=list)


class FallbackSplitItem(BaseModel):
    bucket_id: str
    amount_rupees: float = Field(..., gt=0)


class ResolveOverflowRequest(BaseModel):
    action: Literal["deduct_split", "cancel"]
    fallback_allocations: list[FallbackSplitItem] = Field(default_factory=list)


class ResolveOverflowResponse(BaseModel):
    status: Literal["COMMITTED", "CANCELLED"]
    expense: ExpenseOut
    message: str
    warnings: list[BucketWarningOut] = Field(default_factory=list)
    buckets: list[BucketOut]


class RevertExpenseResponse(BaseModel):
    status: Literal["REVERSED"]
    expense: ExpenseOut
    message: str
    buckets: list[BucketOut]


class PendingOverflowOut(BaseModel):
    pending_overflow_id: str
    expense_id: str
    description: str
    amount_rupees: float
    primary_bucket_id: str
    primary_bucket_name: str
    primary_available_rupees: float
    shortfall_rupees: float
    suggested_fallbacks: list[FallbackOptionOut]
    created_at: datetime


class TransferRequest(BaseModel):
    from_bucket_id: str
    to_bucket_id: str
    amount_rupees: float = Field(..., gt=0)
    note: str = Field(default="Manual bucket rebalance", max_length=255)


class LedgerEntryOut(BaseModel):
    id: str
    bucket_id: str
    bucket_name: str
    entry_type: LedgerEntryType
    delta_rupees: float
    balance_after_rupees: float
    note: str
    created_at: datetime


class CashReceiveRequest(BaseModel):
    source: str = Field(..., min_length=1, max_length=120)
    amount_rupees: float = Field(..., gt=0)
    purpose: str | None = Field(default=None, max_length=255)


class CashUsageItemOut(BaseModel):
    entry_id: str
    expense_id: str | None
    description: str
    category_name: str | None
    amount_rupees: float
    balance_after_rupees: float
    status: str
    created_at: datetime


class CashLotOut(BaseModel):
    id: str
    source: str
    purpose: str | None
    initial_rupees: float
    remaining_rupees: float
    spent_rupees: float
    remaining_pct: float
    created_at: datetime
    usages: list[CashUsageItemOut] = Field(default_factory=list)


class DashboardSummaryOut(BaseModel):
    total_allocated_rupees: float
    total_balance_rupees: float
    total_spent_rupees: float
    total_cash_rupees: float = 0.0
    buckets: list[BucketOut]
    cash_lots: list[CashLotOut] = Field(default_factory=list)
    pending_overflows: list[PendingOverflowOut]
    recent_expenses: list[ExpenseOut]


class DailySpendPointOut(BaseModel):
    date: str
    label: str
    spent_rupees: float
    expense_count: int
    is_weekend: bool


class BucketSpendOut(BaseModel):
    bucket_id: str
    bucket_name: str
    spent_rupees: float
    allocated_rupees: float
    share_pct: float


class DashboardAnalyticsOut(BaseModel):
    days: int
    total_period_spent_rupees: float
    avg_daily_spend_rupees: float
    today_spent_rupees: float
    peak_day_label: str | None = None
    peak_day_rupees: float = 0.0
    daily_series: list[DailySpendPointOut]
    bucket_spend: list[BucketSpendOut]
