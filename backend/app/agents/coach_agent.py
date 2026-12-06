from google import genai
from google.genai import types
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.money import format_inr, rupees_to_paise
from app.memory import pattern_store
from app.services import analytics_service


def generate_coaching_reply(
    db: Session, user_id: str, user_question: str, period_days: int = 30
) -> dict:
    """CoachAgent: combine deterministic analytics signals + semantic memory into JARVIS advice."""
    report = analytics_service.build_coaching_report(
        db, user_id=user_id, period_days=period_days
    )
    memories = pattern_store.search_similar_memories(
        db, user_question, user_id=user_id, top_k=4
    )

    settings = get_settings()
    if settings.agent_mode.lower() == "gemini" and settings.gemini_api_key.strip():
        try:
            facts = {
                "headline": report.headline,
                "total_spent_rupees": report.total_spent_rupees,
                "weekday_avg_rupees": report.weekday_avg_rupees,
                "weekend_avg_rupees": report.weekend_avg_rupees,
                "weekend_spike_ratio": report.weekend_spike_ratio,
                "top_leaks": [l.model_dump() for l in report.merchant_leaks[:3]],
                "runways": [r.model_dump() for r in report.bucket_runways],
                "goals": [g.model_dump() for g in report.goal_paces],
                "recommendations": [r.model_dump() for r in report.recommendations[:3]],
                "recalled_memories": [m.content for m in memories],
            }
            client = genai.Client(api_key=settings.gemini_api_key)
            resp = client.models.generate_content(
                model=settings.gemini_model,
                contents=f"User question: {user_question}\nVerified analytics & memories:\n{facts}",
                config=types.GenerateContentConfig(
                    system_instruction=(
                        "You are JARVIS, a sharp personal finance coach. "
                        "Use ONLY the verified INR figures in the JSON provided—never invent numbers. "
                        "Keep your coaching reply under 4 punchy sentences with 1 concrete action."
                    ),
                    temperature=0.3,
                ),
            )
            text = (resp.text or "").strip()
            if text:
                return {
                    "reply": text,
                    "report": report.model_dump(mode="json"),
                    "memories": [m.model_dump(mode="json") for m in memories],
                    "summary": f"CoachAgent (Gemini) analyzed {len(report.recommendations)} patterns.",
                }
        except Exception:
            pass

    # Deterministic JARVIS coaching reply grounded in exact analytics
    parts: list[str] = [f"Pattern check: {report.headline}."]
    if report.recommendations:
        parts.append(report.recommendations[0].detail)
    if len(report.recommendations) > 1:
        parts.append(f"Also: {report.recommendations[1].title}.")
    if report.goal_paces:
        g = report.goal_paces[0]
        if g.required_monthly_rupees:
            parts.append(
                f"For {g.goal_name}, staying at {format_inr(rupees_to_paise(g.required_monthly_rupees))}/mo keeps you on schedule."
            )

    return {
        "reply": " ".join(parts),
        "report": report.model_dump(mode="json"),
        "memories": [m.model_dump(mode="json") for m in memories],
        "summary": f"CoachAgent analyzed {period_days}d spend ({report.memory_count} memories).",
    }


def search_memory_for_agent(db: Session, user_id: str, query: str) -> dict:
    """Recall past expenses or coaching notes matching a natural-language question."""
    matches = pattern_store.search_similar_memories(db, query, user_id=user_id, top_k=5)
    if not matches:
        return {
            "matches": [],
            "reply": "I don't have matching spending memories for that yet. Keep logging expenses and I'll learn your patterns.",
            "summary": "0 matching memories.",
        }
    lines = [f"• {m.content} (match {int(m.similarity * 100)}%)" for m in matches[:4]]
    return {
        "matches": [m.model_dump(mode="json") for m in matches],
        "reply": "Here's what I remember from your spending history:\n" + "\n".join(lines),
        "summary": f"Recalled {len(matches)} semantic memories.",
    }
