from typing import Literal

from pydantic import BaseModel, Field


class MerchantLeakOut(BaseModel):
    merchant_or_item: str
    tx_count: int
    total_spent_rupees: float
    avg_ticket_rupees: float
    primary_category: str


class BucketRunwayOut(BaseModel):
    bucket_id: str
    bucket_name: str
    balance_rupees: float
    daily_burn_rupees: float
    estimated_days_left: int | None
    status: Literal["HEALTHY", "WATCH", "CRITICAL"]


class GoalPaceOut(BaseModel):
    bucket_id: str
    goal_name: str
    saved_rupees: float
    target_rupees: float
    progress_pct: float
    months_left: int | None
    required_monthly_rupees: float | None
    status: Literal["ON_TRACK", "BEHIND", "ACHIEVED", "NO_DEADLINE"]


class CoachingTipOut(BaseModel):
    severity: Literal["alert", "tip", "win"]
    title: str
    detail: str
    potential_monthly_savings_rupees: float | None = None


class MemoryMatchOut(BaseModel):
    id: str
    memory_type: str
    content: str
    similarity: float
    metadata: dict = Field(default_factory=dict)


class CoachingReportOut(BaseModel):
    headline: str
    period_days: int
    total_spent_rupees: float
    weekday_avg_rupees: float
    weekend_avg_rupees: float
    weekend_spike_ratio: float
    merchant_leaks: list[MerchantLeakOut] = Field(default_factory=list)
    bucket_runways: list[BucketRunwayOut] = Field(default_factory=list)
    goal_paces: list[GoalPaceOut] = Field(default_factory=list)
    recommendations: list[CoachingTipOut] = Field(default_factory=list)
    memory_count: int = 0
