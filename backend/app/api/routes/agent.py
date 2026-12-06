from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.agents.orchestrator import run_agent_turn, run_voice_agent_turn
from app.core.config import get_settings
from app.core.database import get_db
from app.core.security import get_current_user
from app.core.telemetry import get_telemetry_summary
from app.models.user import User
from app.schemas.agent import AgentChatRequest, AgentChatResponse

router = APIRouter(prefix="/agent", tags=["AI Agents"])

MAX_AUDIO_BYTES = 10 * 1024 * 1024


@router.get("/status")
def get_agent_status() -> dict[str, object]:
    settings = get_settings()
    live_ready = (
        settings.agent_mode.lower() == "gemini" and bool(settings.gemini_api_key.strip())
    )
    return {
        "configured_mode": settings.agent_mode,
        "effective_mode": "gemini" if live_ready else "mock",
        "model": settings.gemini_model,
        "voice_capable": True,
        "agents": ["Orchestrator", "IntakeAgent", "VoiceIntakeAgent", "CoachAgent", "GuardAgent"],
        "tools": [
            "record_expense",
            "receive_cash",
            "list_cash_lots",
            "allocate_income",
            "resolve_overflow",
            "revert_expense",
            "get_coaching_insights",
            "search_spending_memory",
            "list_buckets",
            "get_spending_snapshot",
        ],
    }


@router.post("/chat", response_model=AgentChatResponse)
def chat_with_agent(
    payload: AgentChatRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> AgentChatResponse:
    return run_agent_turn(db, payload, current_user.id)


@router.get("/telemetry")
def get_agent_telemetry() -> dict:
    return get_telemetry_summary()


@router.post("/voice", response_model=AgentChatResponse)
async def voice_with_agent(
    file: UploadFile = File(...),
    pending_overflow_id: str | None = Form(default=None),
    fallback_transcript: str | None = Form(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> AgentChatResponse:
    audio_bytes = await file.read()
    if not audio_bytes:
        raise HTTPException(status_code=400, detail="Uploaded audio clip is empty.")
    if len(audio_bytes) > MAX_AUDIO_BYTES:
        raise HTTPException(status_code=413, detail="Audio clip exceeds 10 MB limit.")

    mime_type = file.content_type or "audio/webm"
    return run_voice_agent_turn(
        db=db,
        user_id=current_user.id,
        audio_bytes=audio_bytes,
        mime_type=mime_type,
        pending_overflow_id=pending_overflow_id,
        fallback_transcript=fallback_transcript,
    )
