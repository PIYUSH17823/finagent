from typing import Any

from app.core.money import format_inr, rupees_to_paise
from app.schemas.agent import AgentChatResponse, ToolCallTrace
from app.schemas.ledger import BucketWarningOut, PendingOverflowOut


def apply_guardrails(
    intent: str,
    mode_used: str,
    tool_name: str | None,
    tool_result: dict[str, Any] | None,
    direct_reply: str | None,
    traces: list[ToolCallTrace],
) -> AgentChatResponse:
    """Enforce HITL overflow rules, reversal support, and lively JARVIS persona."""
    if tool_name is None or tool_result is None:
        return AgentChatResponse(
            reply=direct_reply or "Online and ready, Piyush. What are we logging today?",
            intent=intent,  # type: ignore[arg-type]
            mode_used=mode_used,  # type: ignore[arg-type]
            action_status="INFO",
            tool_traces=traces,
            ledger_changed=False,
        )

    if tool_name == "list_buckets":
        items = tool_result.get("buckets", [])
        lines = [
            f"• {b['name']}: {format_inr(rupees_to_paise(b['balance_rupees']))} left"
            + (f" ({b['warning_level']})" if b["warning_level"] != "NONE" else "")
            for b in items
        ]
        reply = "Here's your live bucket readout, Piyush:\n" + "\n".join(lines)
        return AgentChatResponse(
            reply=reply,
            intent="query_status",
            mode_used=mode_used,  # type: ignore[arg-type]
            action_status="INFO",
            tool_traces=traces,
            ledger_changed=False,
        )

    if tool_name == "get_spending_snapshot":
        avail = format_inr(rupees_to_paise(tool_result["total_balance_rupees"]))
        today = format_inr(rupees_to_paise(tool_result["today_spent_rupees"]))
        avg = format_inr(rupees_to_paise(tool_result["avg_daily_spend_rupees"]))
        reply = (
            f"Briefing ready: you've got {avail} in available liquidity. "
            f"Today's spend stands at {today}, against a 14-day daily average of {avg}."
        )
        return AgentChatResponse(
            reply=reply,
            intent="query_status",
            mode_used=mode_used,  # type: ignore[arg-type]
            action_status="INFO",
            tool_traces=traces,
            ledger_changed=False,
        )

    if tool_name == "allocate_income":
        return AgentChatResponse(
            reply=f"Locked and loaded. {tool_result['message']}",
            intent="allocate_income",
            mode_used=mode_used,  # type: ignore[arg-type]
            action_status="COMMITTED",
            tool_traces=traces,
            ledger_changed=True,
        )

    if tool_name == "receive_cash":
        return AgentChatResponse(
            reply=f"Cash logged, Piyush — {tool_result['message']} Every rupee you spend from it will stay traced separately from your bank salary.",
            intent="receive_cash",
            mode_used=mode_used,  # type: ignore[arg-type]
            action_status="COMMITTED",
            tool_traces=traces,
            ledger_changed=True,
        )

    if tool_name == "list_cash_lots":
        lots = tool_result.get("cash_lots", [])
        total_cash = format_inr(rupees_to_paise(tool_result.get("total_cash_rupees", 0)))
        if not lots:
            reply = "You don't have any physical cash lots tracked right now. Tell me 'Got ₹2,000 cash from Rahul' to start tracing one."
        else:
            lines = []
            for lot in lots[:5]:
                rem = format_inr(rupees_to_paise(lot["remaining_rupees"]))
                init = format_inr(rupees_to_paise(lot["initial_rupees"]))
                usages = [u for u in lot.get("usages", []) if u.get("status") != "reversed"]
                usage_str = (
                    " | Spent on: "
                    + ", ".join(
                        f"{u['description']} ({format_inr(rupees_to_paise(u['amount_rupees']))} · {u.get('category_name') or 'Cash'})"
                        for u in usages[:4]
                    )
                    if usages
                    else " | Untouched so far"
                )
                lines.append(f"• {lot['source']}: {rem} left of {init}{usage_str}")
            reply = f"Cash in hand: {total_cash}.\n" + "\n".join(lines)
        return AgentChatResponse(
            reply=reply,
            intent="query_status",
            mode_used=mode_used,  # type: ignore[arg-type]
            action_status="INFO",
            tool_traces=traces,
            ledger_changed=False,
        )

    if tool_name == "record_expense":
        if tool_result.get("status") == "ERROR":
            return AgentChatResponse(
                reply=tool_result["message"],
                intent="log_expense",
                mode_used=mode_used,  # type: ignore[arg-type]
                action_status="INFO",
                tool_traces=traces,
                ledger_changed=False,
            )
        warnings = [
            BucketWarningOut.model_validate(w) for w in tool_result.get("warnings", [])
        ]
        if tool_result["status"] == "NEEDS_FALLBACK":
            pending_raw = tool_result.get("pending_overflow")
            pending_obj = (
                PendingOverflowOut.model_validate(pending_raw) if pending_raw else None
            )
            rec_hint = ""
            if pending_obj:
                unprotected = [
                    f for f in pending_obj.suggested_fallbacks
                    if f.can_cover_full and not f.is_protected
                ]
                if unprotected:
                    rec_hint = f" I'd recommend pulling the shortfall from {unprotected[0].bucket_name}."
            return AgentChatResponse(
                reply=f"Hold on — {tool_result['message']}{rec_hint}",
                intent="log_expense",
                mode_used=mode_used,  # type: ignore[arg-type]
                action_status="NEEDS_FALLBACK",
                warnings=warnings,
                pending_overflow=pending_obj,
                tool_traces=traces,
                ledger_changed=False,
            )

        lead = "Heads up — " if warnings else "Done — "
        return AgentChatResponse(
            reply=f"{lead}{tool_result['message']} Say 'undo' or tap Revert if that was a slip.",
            intent="log_expense",
            mode_used=mode_used,  # type: ignore[arg-type]
            action_status="COMMITTED",
            warnings=warnings,
            reversible_expense_id=tool_result.get("expense_id"),
            tool_traces=traces,
            ledger_changed=True,
        )

    if tool_name == "resolve_overflow":
        status_val = tool_result.get("status", "INFO")
        warnings = [
            BucketWarningOut.model_validate(w) for w in tool_result.get("warnings", [])
        ]
        if status_val == "ERROR":
            return AgentChatResponse(
                reply=tool_result["message"],
                intent="resolve_overflow",
                mode_used=mode_used,  # type: ignore[arg-type]
                action_status="INFO",
                tool_traces=traces,
                ledger_changed=False,
            )

        reply = (
            f"Aborted cleanly — {tool_result['message']}"
            if status_val == "CANCELLED"
            else f"Sorted — {tool_result['message']}"
        )
        if tool_result.get("used_protected_bucket"):
            reply += (
                f" Note: {tool_result.get('fallback_bucket_name')} is a protected bucket, "
                "so let's rebalance it later to keep your goal intact."
            )
        mapped_status = "CANCELLED" if status_val == "CANCELLED" else "COMMITTED"
        return AgentChatResponse(
            reply=reply,
            intent="resolve_overflow",
            mode_used=mode_used,  # type: ignore[arg-type]
            action_status=mapped_status,  # type: ignore[arg-type]
            warnings=warnings,
            reversible_expense_id=(
                tool_result.get("expense_id") if mapped_status == "COMMITTED" else None
            ),
            tool_traces=traces,
            ledger_changed=mapped_status == "COMMITTED",
        )

    if tool_name == "revert_expense":
        if tool_result.get("status") == "ERROR":
            return AgentChatResponse(
                reply=tool_result["message"],
                intent="revert_expense",
                mode_used=mode_used,  # type: ignore[arg-type]
                action_status="INFO",
                tool_traces=traces,
                ledger_changed=False,
            )
        return AgentChatResponse(
            reply=f"Rolled back cleanly — {tool_result['message']}",
            intent="revert_expense",
            mode_used=mode_used,  # type: ignore[arg-type]
            action_status="REVERSED",
            tool_traces=traces,
            ledger_changed=True,
        )

    if tool_name == "get_coaching_insights":
        return AgentChatResponse(
            reply=str(tool_result.get("reply", "Spending insights ready.")),
            intent="coaching_advice",
            mode_used=mode_used,  # type: ignore[arg-type]
            action_status="INFO",
            tool_traces=traces,
            ledger_changed=False,
        )

    if tool_name == "search_spending_memory":
        return AgentChatResponse(
            reply=str(tool_result.get("reply", "Memory search complete.")),
            intent="query_status",
            mode_used=mode_used,  # type: ignore[arg-type]
            action_status="INFO",
            tool_traces=traces,
            ledger_changed=False,
        )

    return AgentChatResponse(
        reply=direct_reply or "Done.",
        intent=intent,  # type: ignore[arg-type]
        mode_used=mode_used,  # type: ignore[arg-type]
        action_status="INFO",
        tool_traces=traces,
        ledger_changed=False,
    )
