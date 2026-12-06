import re
from dataclasses import dataclass
from typing import Any

from google import genai
from google.genai import types

from app.core.config import get_settings
from app.models.ledger import Bucket
from app.schemas.ledger import PendingOverflowOut
from app.tools.finance_tools import GEMINI_TOOL_DECLARATIONS


@dataclass
class PlannedToolCall:
    intent: str
    tool_name: str | None
    arguments: dict[str, Any]
    direct_reply: str | None = None
    transcript: str | None = None
    mode_used: str = "mock"
    fallback_note: str | None = None


def _extract_amount(text: str) -> float | None:
    # Support formats like "₹450", "Rs. 1,200.50", "1.5k", "450"
    cleaned = text.replace(",", "")
    k_match = re.search(r"(?:₹|rs\.?|inr)?\s*(\d+(?:\.\d+)?)\s*k\b", cleaned, re.I)
    if k_match:
        return round(float(k_match.group(1)) * 1000.0, 2)

    num_match = re.search(r"(?:₹|rs\.?|inr)?\s*(\d+(?:\.\d+)?)", cleaned, re.I)
    if num_match:
        val = float(num_match.group(1))
        return val if val > 0 else None
    return None


def _infer_bucket_name(text: str, buckets: list[Bucket]) -> str:
    lower = text.lower()
    for b in buckets:
        if b.name.lower() in lower or b.slug.replace("-", " ") in lower:
            return b.name

    keyword_map = [
        (["petrol", "diesel", "fuel", "cng", "indianoil", "hpcl", "bpcl", "shell"], "Fuel"),
        (["parent", "mom", "dad", "mother", "father", "home transfer"], "Parents"),
        (["mutual fund", "sip", "nifty", "index fund", "zerodha", "groww"], "Mutual Funds"),
        (["ring", "proposal", "jewel", "tanishq", "caratlane"], "Ring for GF"),
        (["saving", "emergency", "fd"], "Savings"),
    ]
    for keywords, target in keyword_map:
        if any(k in lower for k in keywords):
            return target
    return "Normal Expense"


def _extract_merchant(text: str) -> str | None:
    m = re.search(r"\bat\s+([A-Za-z0-9][A-Za-z0-9 &._-]{1,35})", text, re.I)
    if not m:
        return None
    merchant = m.group(1).strip(" .,!?")
    return merchant or None


def _extract_description(text: str, bucket_name: str, merchant: str | None) -> str:
    # Strip leading verbs and amount tokens for a clean expense description
    cleaned = re.sub(
        r"^(i\s+)?(just\s+)?(spent|paid|logged|bought|add|log)\s+",
        "",
        text.strip(),
        flags=re.I,
    )
    cleaned = re.sub(
        r"(?:₹|rs\.?|inr)?\s*\d+(?:,\d{3})*(?:\.\d+)?\s*k?\b",
        "",
        cleaned,
        count=1,
        flags=re.I,
    )
    cleaned = re.sub(r"\b(on|for|rupees|inr)\b", " ", cleaned, flags=re.I)
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" .,-")
    if cleaned:
        return cleaned[:120].capitalize()
    if merchant:
        return f"{bucket_name} at {merchant}"
    return f"{bucket_name} expense"


def plan_action_mock(
    message: str,
    buckets: list[Bucket],
    pending_overflows: list[PendingOverflowOut],
    explicit_pending_id: str | None = None,
) -> PlannedToolCall:
    """Deterministic offline NLP planner mirroring Gemini tool-calling outputs."""
    text = message.strip()
    lower = text.lower()

    # 1. Check if replying to an active HITL overflow
    active_pending = None
    if explicit_pending_id:
        active_pending = next(
            (p for p in pending_overflows if p.pending_overflow_id == explicit_pending_id),
            None,
        )
    elif pending_overflows and any(
        kw in lower for kw in ["cancel", "deduct", "use ", "from ", "cover", "take "]
    ):
        active_pending = pending_overflows[0]

    if active_pending:
        if any(kw in lower for kw in ["cancel", "abort", "skip", "nevermind", "stop"]):
            return PlannedToolCall(
                intent="resolve_overflow",
                tool_name="resolve_overflow",
                arguments={
                    "pending_overflow_id": active_pending.pending_overflow_id,
                    "action": "cancel",
                },
            )
        for b in buckets:
            if b.id != active_pending.primary_bucket_id and (
                b.name.lower() in lower or b.slug.replace("-", " ") in lower
            ):
                return PlannedToolCall(
                    intent="resolve_overflow",
                    tool_name="resolve_overflow",
                    arguments={
                        "pending_overflow_id": active_pending.pending_overflow_id,
                        "action": "deduct_split",
                        "fallback_bucket_name": b.name,
                    },
                )

    # 1.5 Undo / Revert mistaken transaction intent
    if any(
        kw in lower
        for kw in ["undo", "revert", "rollback", "roll back", "mistake", "wrong entry", "take back"]
    ) and not active_pending:
        return PlannedToolCall(
            intent="revert_expense",
            tool_name="revert_expense",
            arguments={},
        )

    # 1.75 Receive cash from someone / ATM withdrawal
    if "cash" in lower and any(
        kw in lower for kw in ["got ", "received", "gave me", "handed", "from ", "withdrew", "atm"]
    ) and not any(kw in lower for kw in ["spent", "paid", "bought"]):
        amt = _extract_amount(text)
        if amt:
            src_match = re.search(
                r"(?:from|by)\s+([A-Za-z][A-Za-z0-9 ]{1,30}?)(?:\s+for\s+|$|\.|,)",
                text,
                re.I,
            )
            purpose_match = re.search(r"\bfor\s+([A-Za-z0-9 ,._-]{2,60})", text, re.I)
            source = (
                "ATM Withdrawal"
                if "atm" in lower or "withdrew" in lower
                else src_match.group(1).strip()
                if src_match
                else "Cash Handover"
            )
            purpose = purpose_match.group(1).strip(" .") if purpose_match else None
            return PlannedToolCall(
                intent="receive_cash",
                tool_name="receive_cash",
                arguments={"source": source, "amount_rupees": amt, "purpose": purpose},
            )

    # 1.8 Cash usage trace / balance query
    if "cash" in lower and any(
        kw in lower for kw in ["where did", "trace", "how much", "left", "remaining", "balance", "status", "spent from"]
    ) and not any(kw in lower for kw in ["spent ", "paid ", "bought "]):
        src_match = re.search(
            r"(?:where did|from|of)\s+([A-Za-z]+)(?:'s)?\s+cash",
            text,
            re.I,
        )
        return PlannedToolCall(
            intent="query_status",
            tool_name="list_cash_lots",
            arguments={"source_filter": src_match.group(1) if src_match else None},
        )

    # 2. Income allocation intent
    if any(kw in lower for kw in ["salary", "income", "bonus", "freelance", "allocate"]):
        amt = _extract_amount(text)
        if amt:
            source = "Bonus" if "bonus" in lower else "Freelance" if "freelance" in lower else "Monthly Salary"
            return PlannedToolCall(
                intent="allocate_income",
                tool_name="allocate_income",
                arguments={"source": source, "total_rupees": amt},
            )

    # 2.5 Coaching & pattern learning advice intent
    if any(
        kw in lower
        for kw in [
            "overspend",
            "improve",
            "advice",
            "coach",
            "pattern",
            "habit",
            "careful",
            "save more",
            "on track",
            "pace",
            "leak",
            "insight",
        ]
    ):
        return PlannedToolCall(
            intent="coaching_advice",
            tool_name="get_coaching_insights",
            arguments={"question": text, "period_days": 30},
        )

    # 2.6 Semantic spending memory recall
    if any(
        kw in lower
        for kw in ["what did i spend on", "remember", "recall", "history for", "search spending"]
    ):
        return PlannedToolCall(
            intent="query_status",
            tool_name="search_spending_memory",
            arguments={"query": text},
        )

    # 3. Query / status / summary intent
    if any(
        kw in lower
        for kw in [
            "how much",
            "balance",
            "remaining",
            "left",
            "status",
            "summary",
            "snapshot",
            "daily spend",
            "progress",
            "buckets",
        ]
    ) and not any(kw in lower for kw in ["spent", "paid", "bought"]):
        if any(kw in lower for kw in ["daily", "spend", "snapshot", "today", "average"]):
            return PlannedToolCall(
                intent="query_status",
                tool_name="get_spending_snapshot",
                arguments={"days": 14},
            )
        return PlannedToolCall(
            intent="query_status",
            tool_name="list_buckets",
            arguments={"include_hidden": False},
        )

    # 4. Expense logging intent (bucket or physical cash)
    amt = _extract_amount(text)
    if amt is not None:
        is_cash = bool(re.search(r"\b(cash|in cash|by cash)\b", lower))
        cash_source_match = (
            re.search(r"(?:from|using)\s+([A-Za-z]+)(?:'s)?(?:\s+cash)?", text, re.I)
            if is_cash
            else None
        )
        cash_source_hint = (
            cash_source_match.group(1).strip()
            if cash_source_match and cash_source_match.group(1).lower() not in {"my", "the", "cash"}
            else None
        )
        bucket_name = _infer_bucket_name(text, buckets)
        merchant = _extract_merchant(text)
        clean_for_desc = re.sub(r"\b(in\s+cash|by\s+cash|cash)\b", "", text, flags=re.I)
        if cash_source_match:
            clean_for_desc = clean_for_desc.replace(cash_source_match.group(0), "")
        description = _extract_description(clean_for_desc, bucket_name, merchant)
        return PlannedToolCall(
            intent="log_expense",
            tool_name="record_expense",
            arguments={
                "description": description,
                "amount_rupees": amt,
                "bucket_name": bucket_name,
                "merchant": merchant,
                "payment_mode": "cash" if is_cash else "bucket",
                "cash_source_hint": cash_source_hint,
            },
        )

    if any(kw in lower for kw in ["hey", "hello", "hi ", "jarvis", "morning", "evening"]) and amt is None:
        return PlannedToolCall(
            intent="general_help",
            tool_name=None,
            arguments={},
            direct_reply=(
                "Always online and sharp, Piyush. Tell me what you spent, ask for your bucket status, "
                "or say 'undo' anytime if either of us slips up."
            ),
        )

    return PlannedToolCall(
        intent="general_help",
        tool_name=None,
        arguments={},
        direct_reply=(
            "Standing by, Piyush. Try saying 'Spent ₹450 on petrol at IndianOil', "
            "'Got ₹50,000 salary', 'Undo last expense', or 'How are my buckets looking?'"
        ),
    )


def _build_system_prompt(
    buckets: list[Bucket], pending_overflows: list[PendingOverflowOut]
) -> str:
    bucket_context = ", ".join(
        f"{b.name} (balance ₹{b.balance_paise / 100:.2f}, protected={b.is_protected})"
        for b in buckets
        if not b.is_hidden
    )
    pending_context = (
        "; ".join(
            f"pending_overflow_id={p.pending_overflow_id}, item='{p.description}', shortfall=₹{p.shortfall_rupees}"
            for p in pending_overflows
        )
        or "None"
    )
    return (
        "You are JARVIS, Piyush's witty, razor-sharp personal finance AI (currency INR). "
        "Never calculate balances yourself; always call one of the provided tools when he "
        "wants to log an expense, allocate income, resolve a pending overflow, revert a mistaken transaction, "
        "or inspect balances. "
        f"Active buckets: {bucket_context}. Active pending overflows: {pending_context}."
    )


def _extract_gemini_plan(
    response: Any, transcript: str | None = None
) -> PlannedToolCall | None:
    intent_map = {
        "record_expense": "log_expense",
        "allocate_income": "allocate_income",
        "receive_cash": "receive_cash",
        "resolve_overflow": "resolve_overflow",
        "revert_expense": "revert_expense",
        "get_coaching_insights": "coaching_advice",
        "search_spending_memory": "query_status",
        "list_buckets": "query_status",
        "list_cash_lots": "query_status",
        "get_spending_snapshot": "query_status",
    }
    for cand in response.candidates or []:
        for part in cand.content.parts or []:
            fc = getattr(part, "function_call", None)
            if fc:
                return PlannedToolCall(
                    intent=intent_map.get(fc.name, "general_help"),
                    tool_name=fc.name,
                    arguments=dict(fc.args or {}),
                    transcript=transcript,
                    mode_used="gemini",
                )
    text_reply = (response.text or "").strip()
    if text_reply:
        return PlannedToolCall(
            intent="general_help",
            tool_name=None,
            arguments={},
            direct_reply=text_reply,
            transcript=transcript,
            mode_used="gemini",
        )
    return None


def plan_action(
    message: str,
    buckets: list[Bucket],
    pending_overflows: list[PendingOverflowOut],
    explicit_pending_id: str | None = None,
) -> PlannedToolCall:
    """Use Google Gemini function-calling when configured, otherwise deterministic mock mode."""
    settings = get_settings()
    if settings.agent_mode.lower() != "gemini" or not settings.gemini_api_key.strip():
        return plan_action_mock(message, buckets, pending_overflows, explicit_pending_id)

    system_prompt = _build_system_prompt(buckets, pending_overflows)

    try:
        client = genai.Client(api_key=settings.gemini_api_key)
        response = client.models.generate_content(
            model=settings.gemini_model,
            contents=message,
            config=types.GenerateContentConfig(
                system_instruction=system_prompt,
                tools=[GEMINI_TOOL_DECLARATIONS],
                temperature=0.0,
            ),
        )
        parsed = _extract_gemini_plan(response)
        if parsed:
            return parsed
    except Exception as exc:
        fallback = plan_action_mock(message, buckets, pending_overflows, explicit_pending_id)
        fallback.fallback_note = f"Gemini call failed ({exc}); used offline mock planner."
        return fallback

    return plan_action_mock(message, buckets, pending_overflows, explicit_pending_id)


def plan_action_from_audio(
    audio_bytes: bytes,
    mime_type: str,
    buckets: list[Bucket],
    pending_overflows: list[PendingOverflowOut],
    explicit_pending_id: str | None = None,
    fallback_transcript: str | None = None,
) -> PlannedToolCall:
    """Understand spoken audio directly with Gemini Multimodal or use client/test transcript."""
    settings = get_settings()
    if settings.agent_mode.lower() == "gemini" and settings.gemini_api_key.strip():
        system_prompt = _build_system_prompt(buckets, pending_overflows)
        try:
            client = genai.Client(api_key=settings.gemini_api_key)
            response = client.models.generate_content(
                model=settings.gemini_model,
                contents=[
                    types.Part.from_bytes(data=audio_bytes, mime_type=mime_type),
                    (
                        "Listen carefully to the user's spoken Indian-English/Hinglish finance command "
                        "and immediately call the appropriate tool."
                    ),
                ],
                config=types.GenerateContentConfig(
                    system_instruction=system_prompt,
                    tools=[GEMINI_TOOL_DECLARATIONS],
                    temperature=0.0,
                ),
            )
            parsed = _extract_gemini_plan(
                response, transcript=fallback_transcript or "[Voice audio processed by Gemini]"
            )
            if parsed:
                return parsed
        except Exception as exc:
            if fallback_transcript:
                fb = plan_action_mock(
                    fallback_transcript, buckets, pending_overflows, explicit_pending_id
                )
                fb.transcript = fallback_transcript
                fb.fallback_note = f"Gemini audio failed ({exc}); used transcript fallback."
                return fb

    if fallback_transcript and fallback_transcript.strip():
        planned = plan_action_mock(
            fallback_transcript, buckets, pending_overflows, explicit_pending_id
        )
        planned.transcript = fallback_transcript.strip()
        return planned

    return PlannedToolCall(
        intent="general_help",
        tool_name=None,
        arguments={},
        transcript="[Audio clip received]",
        direct_reply=(
            "Audio clip received in offline mock mode. For direct raw-audio understanding, "
            "set AGENT_MODE=gemini with your GEMINI_API_KEY in backend/.env—or use browser live speech."
        ),
    )
