import time
from typing import Any

from sqlalchemy.orm import Session

from app.agents.guard_agent import apply_guardrails
from app.agents.intake_agent import (
    PlannedToolCall,
    plan_action,
    plan_action_from_audio,
)
from app.core.telemetry import record_agent_event
from app.schemas.agent import AgentChatRequest, AgentChatResponse, ToolCallTrace
from app.services import ledger_service
from app.tools import finance_tools


def _execute_plan(
    db: Session,
    user_id: str,
    plan: PlannedToolCall,
    intake_agent_name: str,
    intake_ms: float,
) -> AgentChatResponse:
    """Shared deterministic tool-execution & GuardAgent pipeline for text and voice."""
    traces: list[ToolCallTrace] = []

    intake_summary = (
        f"Planned tool '{plan.tool_name}'"
        if plan.tool_name
        else "Direct conversational response"
    )
    if plan.fallback_note:
        intake_summary = f"{intake_summary} ({plan.fallback_note})"

    traces.append(
        ToolCallTrace(
            agent_name=intake_agent_name,
            tool_name=plan.tool_name or "none",
            arguments=plan.arguments,
            result_summary=intake_summary,
            duration_ms=intake_ms,
        )
    )

    tool_result: dict[str, Any] | None = None
    if plan.tool_name:
        t1 = time.perf_counter()
        if plan.tool_name == "record_expense":
            tool_result = finance_tools.record_expense_tool(
                db=db,
                user_id=user_id,
                description=str(plan.arguments.get("description", "Expense")),
                amount_rupees=float(plan.arguments["amount_rupees"]),
                bucket_name=str(plan.arguments.get("bucket_name", "Normal Expense")),
                merchant=plan.arguments.get("merchant"),
                payment_mode=str(plan.arguments.get("payment_mode", "bucket")),
                cash_source_hint=plan.arguments.get("cash_source_hint"),
            )
        elif plan.tool_name == "receive_cash":
            tool_result = finance_tools.receive_cash_tool(
                db=db,
                user_id=user_id,
                source=str(plan.arguments.get("source", "Cash Handover")),
                amount_rupees=float(plan.arguments["amount_rupees"]),
                purpose=plan.arguments.get("purpose"),
            )
        elif plan.tool_name == "list_cash_lots":
            tool_result = finance_tools.list_cash_lots_tool(
                db=db,
                user_id=user_id,
                source_filter=plan.arguments.get("source_filter"),
            )
        elif plan.tool_name == "allocate_income":
            tool_result = finance_tools.allocate_income_tool(
                db=db,
                user_id=user_id,
                source=str(plan.arguments.get("source", "Monthly Salary")),
                total_rupees=float(plan.arguments["total_rupees"]),
            )
        elif plan.tool_name == "resolve_overflow":
            tool_result = finance_tools.resolve_overflow_tool(
                db=db,
                user_id=user_id,
                pending_overflow_id=str(plan.arguments["pending_overflow_id"]),
                action=str(plan.arguments.get("action", "deduct_split")),
                fallback_bucket_name=plan.arguments.get("fallback_bucket_name"),
            )
        elif plan.tool_name == "get_spending_snapshot":
            tool_result = finance_tools.get_spending_snapshot_tool(
                db=db,
                user_id=user_id,
                days=int(plan.arguments.get("days", 14)),
            )
        elif plan.tool_name == "list_buckets":
            tool_result = finance_tools.list_buckets_tool(
                db=db,
                user_id=user_id,
                include_hidden=bool(plan.arguments.get("include_hidden", False)),
            )
        elif plan.tool_name == "revert_expense":
            tool_result = finance_tools.revert_expense_tool(
                db=db,
                user_id=user_id,
                expense_id=plan.arguments.get("expense_id"),
            )
        elif plan.tool_name == "get_coaching_insights":
            tool_result = finance_tools.get_coaching_insights_tool(
                db=db,
                user_id=user_id,
                question=str(plan.arguments.get("question", "Where can I improve?")),
                period_days=int(plan.arguments.get("period_days", 30)),
            )
        elif plan.tool_name == "search_spending_memory":
            tool_result = finance_tools.search_spending_memory_tool(
                db=db,
                user_id=user_id,
                query=str(plan.arguments.get("query", "")),
            )
        tool_ms = round((time.perf_counter() - t1) * 1000.0, 2)
        traces.append(
            ToolCallTrace(
                agent_name="FinanceTools",
                tool_name=plan.tool_name,
                arguments=plan.arguments,
                result_summary=str(
                    (tool_result or {}).get("summary", "Executed tool successfully.")
                ),
                duration_ms=tool_ms,
            )
        )

    t2 = time.perf_counter()
    response = apply_guardrails(
        intent=plan.intent,
        mode_used=plan.mode_used,
        tool_name=plan.tool_name,
        tool_result=tool_result,
        direct_reply=plan.direct_reply,
        traces=traces,
    )
    response.transcript = plan.transcript
    guard_ms = round((time.perf_counter() - t2) * 1000.0, 2)
    response.tool_traces.append(
        ToolCallTrace(
            agent_name="GuardAgent",
            tool_name="policy_check",
            arguments={"action_status": response.action_status},
            result_summary=(
                f"Status={response.action_status}, warnings={len(response.warnings)}, "
                f"hitl={'yes' if response.pending_overflow else 'no'}"
            ),
            duration_ms=guard_ms,
        )
    )
    total_ms = sum(t.duration_ms for t in response.tool_traces)
    tools_called = [
        t.tool_name
        for t in response.tool_traces
        if t.agent_name == "FinanceTools"
    ]
    record_agent_event(
        intent=response.intent,
        mode_used=response.mode_used,
        action_status=response.action_status,
        total_ms=total_ms,
        tools_called=tools_called,
    )
    return response


def run_agent_turn(db: Session, req: AgentChatRequest, user_id: str) -> AgentChatResponse:
    """Coordinate IntakeAgent -> FinanceTools -> GuardAgent for text chat."""
    buckets = ledger_service.list_buckets(db, user_id)
    pending_overflows = ledger_service.list_pending_overflows(db, user_id)
    t0 = time.perf_counter()
    plan = plan_action(
        message=req.message,
        buckets=buckets,
        pending_overflows=pending_overflows,
        explicit_pending_id=req.pending_overflow_id,
    )
    intake_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    return _execute_plan(db, user_id, plan, "IntakeAgent", intake_ms)


def run_voice_agent_turn(
    db: Session,
    user_id: str,
    audio_bytes: bytes,
    mime_type: str,
    pending_overflow_id: str | None = None,
    fallback_transcript: str | None = None,
) -> AgentChatResponse:
    """Coordinate VoiceIntakeAgent -> FinanceTools -> GuardAgent for audio input."""
    buckets = ledger_service.list_buckets(db, user_id)
    pending_overflows = ledger_service.list_pending_overflows(db, user_id)
    t0 = time.perf_counter()
    plan = plan_action_from_audio(
        audio_bytes=audio_bytes,
        mime_type=mime_type,
        buckets=buckets,
        pending_overflows=pending_overflows,
        explicit_pending_id=pending_overflow_id,
        fallback_transcript=fallback_transcript,
    )
    intake_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    return _execute_plan(db, user_id, plan, "VoiceIntakeAgent", intake_ms)
