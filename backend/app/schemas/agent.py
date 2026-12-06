from typing import Any, Literal

from pydantic import BaseModel, Field

from app.schemas.ledger import BucketWarningOut, PendingOverflowOut


class AgentChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=1000)
    pending_overflow_id: str | None = None


class ToolCallTrace(BaseModel):
    agent_name: str
    tool_name: str
    arguments: dict[str, Any] = Field(default_factory=dict)
    result_summary: str
    duration_ms: float


class AgentChatResponse(BaseModel):
    reply: str
    transcript: str | None = None
    intent: Literal[
        "log_expense",
        "allocate_income",
        "receive_cash",
        "resolve_overflow",
        "revert_expense",
        "coaching_advice",
        "query_status",
        "general_help",
    ]
    mode_used: Literal["mock", "gemini"]
    action_status: Literal["INFO", "COMMITTED", "NEEDS_FALLBACK", "CANCELLED", "REVERSED"]
    warnings: list[BucketWarningOut] = Field(default_factory=list)
    pending_overflow: PendingOverflowOut | None = None
    reversible_expense_id: str | None = None
    tool_traces: list[ToolCallTrace] = Field(default_factory=list)
    ledger_changed: bool = False
