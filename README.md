# FinAgent — AI Personal Finance & Goal Coach

A hands-on learning journey project built with **FastAPI, SQLAlchemy (async), PostgreSQL/SQLite, Google Gemini API, React + TypeScript, Docker, and pytest**.

## Why This Project Makes You an AI Backend Engineer

Most tutorials stop at *"call an LLM and parse JSON."* Real AI backend engineering requires:
1. **Deterministic Core + Agentic Edge** *(Phase 1)*: Money math uses integer paise and immutable double-entry-style `LedgerEntry` rows inside atomic transactions—never LLM arithmetic.
2. **Multi-Agent Tool Calling & Human-in-the-Loop (HITL)** *(Phase 2)*: Specialized agents (`Intake Agent`, `Ledger Guard Agent`, `Coach Agent`) call strict Pydantic-validated tools and pause for user approval (`PendingOverflow`) when a bucket runs out.
3. **Behavioral Memory & Pattern Learning** *(Phase 3)*: Embeddings + semantic memory over expenses and coaching insights (`pgvector` in Postgres / cosine fallback in SQLite) to spot spending leaks and protect long-term goals (like a 1-year Ring fund).
4. **Proactive Reminders, Observability & Evals** *(Phase 4)*: Scheduled daily reminder jobs, token/latency tracing, automated `pytest` agent evals, and Docker + Cloud Run deployment.

## Default Buckets
- **Parents** *(Protected, Fixed Obligation)*
- **Normal Expense** *(Flexible)*
- **Fuel** *(Flexible)*
- **Savings** *(Investment)*
- **Mutual Funds** *(Protected, Investment)*
- **Ring for GF** *(Protected, 1-Year Goal — ₹1,00,000 target)*

## Running Phase 1 Locally

```powershell
cd backend
.venv\Scripts\uvicorn app.main:app --reload --port 8000
```

Run tests:
```powershell
cd backend
.venv\Scripts\pytest -v
```
