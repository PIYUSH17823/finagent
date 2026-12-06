import hashlib
import math
import re

from google import genai
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.money import format_inr
from app.models.ledger import Expense
from app.models.memory import PatternMemory
from app.schemas.insights import MemoryMatchOut

EMBED_DIM = 128


def _local_hash_embedding(text: str, dim: int = EMBED_DIM) -> list[float]:
    """Deterministic normalized bag-of-tokens + char-3gram embedding for offline/free semantic search."""
    vec = [0.0] * dim
    tokens = re.findall(r"[a-z0-9]+", text.lower())
    if not tokens:
        return vec

    features: list[str] = list(tokens)
    for tok in tokens:
        if len(tok) >= 3:
            for i in range(len(tok) - 2):
                features.append(f"3g:{tok[i : i + 3]}")

    for feat in features:
        digest = hashlib.sha256(feat.encode("utf-8")).digest()
        idx = int.from_bytes(digest[:2], "big") % dim
        sign = 1.0 if (digest[2] % 2 == 0) else -1.0
        vec[idx] += sign

    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [round(v / norm, 6) for v in vec]


def embed_text(text: str) -> list[float]:
    """Embed text using Gemini Embeddings in live mode, or deterministic local vector offline."""
    settings = get_settings()
    if settings.agent_mode.lower() == "gemini" and settings.gemini_api_key.strip():
        try:
            client = genai.Client(api_key=settings.gemini_api_key)
            resp = client.models.embed_content(
                model="text-embedding-004",
                contents=text,
            )
            values = getattr(resp.embeddings[0], "values", None) if resp.embeddings else None
            if values:
                return list(values)
        except Exception:
            pass
    return _local_hash_embedding(text)


def cosine_similarity(a: list[float], b: list[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0.0 or nb == 0.0:
        return 0.0
    return round(dot / (na * nb), 4)


def index_expense_memory(
    db: Session, expense: Expense, bucket_name: str, user_id: str | None = None
) -> PatternMemory:
    """Persist a semantic memory node whenever an expense commits."""
    resolved_user_id = user_id or expense.user_id
    existing = db.scalar(
        select(PatternMemory).where(
            PatternMemory.memory_type == "expense_event",
            PatternMemory.source_id == expense.id,
        )
    )
    if existing:
        return existing

    day_name = expense.incurred_at.strftime("%A")
    mode_tag = "cash" if expense.payment_mode == "cash" else "bank/upi"
    merchant_part = f" at {expense.merchant}" if expense.merchant else ""
    content = (
        f"Spent {format_inr(expense.amount_paise)} on {expense.description}"
        f"{merchant_part} under {bucket_name} via {mode_tag} on {day_name}."
    )
    mem = PatternMemory(
        user_id=resolved_user_id,
        memory_type="expense_event",
        source_id=expense.id,
        content=content,
        metadata_json={
            "bucket_name": bucket_name,
            "merchant": expense.merchant,
            "payment_mode": expense.payment_mode,
            "amount_paise": expense.amount_paise,
            "weekday": day_name,
        },
        embedding=embed_text(content),
    )
    db.add(mem)
    db.commit()
    db.refresh(mem)
    return mem


def save_insight_memory(
    db: Session,
    title: str,
    detail: str,
    metadata: dict | None = None,
    user_id: str | None = None,
) -> PatternMemory:
    """Store a coaching insight if an identical title wasn't recently saved."""
    content = f"{title}: {detail}"
    stmt = select(PatternMemory).where(
        PatternMemory.memory_type == "coaching_insight",
        PatternMemory.content == content,
    )
    if user_id is not None:
        stmt = stmt.where(PatternMemory.user_id == user_id)
    latest = db.scalar(stmt.limit(1))
    if latest:
        return latest

    mem = PatternMemory(
        user_id=user_id,
        memory_type="coaching_insight",
        content=content,
        metadata_json=metadata or {"title": title},
        embedding=embed_text(content),
    )
    db.add(mem)
    db.commit()
    db.refresh(mem)
    return mem


def search_similar_memories(
    db: Session, query: str, user_id: str | None = None, top_k: int = 5
) -> list[MemoryMatchOut]:
    """Semantic similarity search over PatternMemory rows."""
    q_vec = embed_text(query)
    stmt = select(PatternMemory)
    if user_id is not None:
        stmt = stmt.where(PatternMemory.user_id == user_id)
    rows = list(
        db.scalars(stmt.order_by(desc(PatternMemory.created_at)).limit(300)).all()
    )
    scored: list[tuple[float, PatternMemory]] = []
    for row in rows:
        sim = cosine_similarity(q_vec, row.embedding)
        # Boost direct keyword overlap gently so exact merchant/category queries always surface
        q_tokens = set(re.findall(r"[a-z0-9]+", query.lower()))
        c_tokens = set(re.findall(r"[a-z0-9]+", row.content.lower()))
        overlap = len(q_tokens & c_tokens) / max(1, len(q_tokens))
        combined = round(sim * 0.7 + overlap * 0.3, 4)
        scored.append((combined, row))

    scored.sort(key=lambda pair: -pair[0])
    return [
        MemoryMatchOut(
            id=row.id,
            memory_type=row.memory_type,
            content=row.content,
            similarity=score,
            metadata=row.metadata_json,
        )
        for score, row in scored[:top_k]
        if score > 0.05
    ]


def count_memories(db: Session, user_id: str | None = None) -> int:
    stmt = select(func.count(PatternMemory.id))
    if user_id is not None:
        stmt = stmt.where(PatternMemory.user_id == user_id)
    return int(db.scalar(stmt) or 0)


def remove_expense_memory(db: Session, expense_id: str) -> None:
    """Remove semantic memory entry when an expense is reverted."""
    row = db.scalar(
        select(PatternMemory).where(
            PatternMemory.memory_type == "expense_event",
            PatternMemory.source_id == expense_id,
        )
    )
    if row:
        db.delete(row)
        db.commit()
