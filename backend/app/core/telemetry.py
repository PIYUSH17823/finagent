from collections import Counter, deque
from dataclasses import dataclass, field
from datetime import datetime, timezone


@dataclass
class AgentTelemetryEvent:
    intent: str
    mode_used: str
    action_status: str
    total_ms: float
    tools_called: list[str] = field(default_factory=list)
    timestamp: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )


_EVENTS: deque[AgentTelemetryEvent] = deque(maxlen=100)


def record_agent_event(
    intent: str,
    mode_used: str,
    action_status: str,
    total_ms: float,
    tools_called: list[str],
) -> None:
    _EVENTS.append(
        AgentTelemetryEvent(
            intent=intent,
            mode_used=mode_used,
            action_status=action_status,
            total_ms=round(total_ms, 2),
            tools_called=tools_called,
        )
    )


def get_telemetry_summary() -> dict:
    items = list(_EVENTS)
    total = len(items)
    avg_ms = round(sum(e.total_ms for e in items) / total, 2) if total else 0.0
    intent_counts = dict(Counter(e.intent for e in items))
    return {
        "total_calls": total,
        "avg_latency_ms": avg_ms,
        "intent_breakdown": intent_counts,
        "recent_turns": [
            {
                "intent": e.intent,
                "mode_used": e.mode_used,
                "action_status": e.action_status,
                "total_ms": e.total_ms,
                "tools_called": e.tools_called,
                "timestamp": e.timestamp,
            }
            for e in reversed(items[-15:])
        ],
    }
