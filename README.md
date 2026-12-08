# FinAgent — Multi-User AI Personal Finance & Goal Coach

A production-grade, multi-user personal finance SaaS and **J.A.R.V.I.S Voice Ledger** built with **FastAPI, SQLAlchemy 2.0, PostgreSQL (Supabase) / SQLite, Google Gemini API, React + TypeScript, Docker, GCP Cloud Run, GitHub Actions, and pytest**.

---

## Architecture Overview

```
React + TypeScript SPA (PC Command Center + Mobile Phone UI + JARVIS Voice HUD)
        │  HTTPS / Authorization: Bearer <HS256 JWT>
        ▼
Single-Container FastAPI + Static Assets (Docker on GCP Cloud Run, port 8080)
  ├── Auth & Tenant Isolation ──► PBKDF2-HMAC-SHA256 + HS256 JWT (user_id scoped)
  ├── Multi-Agent Pipeline    ──► IntakeAgent / VoiceIntakeAgent -> FinanceTools -> GuardAgent
  ├── Behavioral Coach & RAG  ──► CoachAgent + Deterministic Analytics + PatternMemory
  ├── Proactive Scheduler     ──► Async lifespan reminder loop (daily check-ins)
  └── Deterministic Ledger    ──► Integer paise math + immutable LedgerEntry & CashLot rows
        │
        ▼
Supabase PostgreSQL (Session/Transaction Pooler) / Local SQLite (finagent.db)
```

---

## Key Engineering Features (Phases 1–5)

1. **Deterministic Core + Agentic Edge** *(Phase 1)*
   - All money math runs in **integer paise** (`1 INR = 100 paise`) via [`money.py`](backend/app/core/money.py)—LLMs never compute balances.
   - Every balance change writes an immutable `LedgerEntry` inside the same database transaction.
   - **Human-in-the-Loop (HITL) Overflow Guardrails**: Buckets never go negative; insufficient-balance expenses pause in `AWAITING_FALLBACK` (`PendingOverflow`) until the user picks fallback bucket(s) or cancels.
2. **J.A.R.V.I.S Voice HUD, Cash Lots & Reversals** *(Phase 2)*
   - Dual **PC Command Center** + **Phone UI** (`< 768px` auto-switch + manual toggle) with a floating Arc-Orb voice/text HUD.
   - Supports **dual `AGENT_MODE=mock` (offline deterministic parity)** and **`AGENT_MODE=gemini` (live Gemini API + multimodal audio upload)**.
   - **Physical Cash Lots (`CashLot`)**: Track cash received from people/ATMs separately from bank salary buckets with FIFO or source-named deductions and full compensating `REVERSAL` entries.
3. **Behavioral CoachAgent & Semantic Pattern Memory** *(Phase 3)*
   - [`analytics_service.py`](backend/app/services/analytics_service.py) computes weekday vs. weekend spend ratios, recurring merchant leaks, bucket runway days, and monthly goal pace deterministically before passing verified JSON facts to [`coach_agent.py`](backend/app/agents/coach_agent.py).
   - [`pattern_store.py`](backend/app/memory/pattern_store.py) embeds committed expenses (Gemini `text-embedding-004` live, 128-dim hashed vector offline) for semantic recall and removes embeddings when expenses are reverted.
4. **Daily Reminders, Telemetry, Agent Evals & Cloud Run** *(Phase 4)*
   - In-process async check-in scheduler ([`scheduler.py`](backend/app/jobs/scheduler.py)), agent latency/outcome telemetry (`/api/v1/agent/telemetry`), automated golden agent evals (`tests/evals/test_agent_evals.py`), GitHub Actions CI ([`.github/workflows/ci.yml`](.github/workflows/ci.yml)), and multi-stage [`Dockerfile`](Dockerfile).
5. **Multi-User SaaS Auth, Goal Deletion & 1-Click Reset** *(Phase 5)*
   - Sign Up / Sign In with stateless HS256 JWTs, strict `user_id` isolation across all 10 domain/memory/reminder tables, safe goal/bucket delete & archive with balance transfer, and a confirmation-gated **Reset All Data** flow.

---

## Starter Buckets for New Accounts
New signups start with `₹0` balances, zero personal goals, and 5 generic starter buckets:
- **Parents** *(Protected, Fixed Obligation — 20%)*
- **Normal Expense** *(Flexible — 35%)*
- **Fuel** *(Flexible — 10%)*
- **Savings** *(Investment — 20%)*
- **Mutual Funds** *(Protected, Investment — 15%)*

---

## Running Locally

### 1. Backend
```powershell
cd backend
.\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000
```

### 2. Frontend
```powershell
cd frontend
npm install
npm run dev
```

### 3. Tests & Verification
```powershell
# Backend unit, integration, SaaS isolation & golden agent eval tests
cd backend
.\.venv\Scripts\pytest.exe -v

# Frontend TypeScript check & production Vite build
cd frontend
npm run build
```

---

## Cloud Run + Supabase Environment Variables
| Variable | Purpose |
| --- | --- |
| `DATABASE_URL` | Supabase Session/Transaction Pooler `postgresql://...` URI (falls back to local SQLite if unset) |
| `AGENT_MODE` | `gemini` for live Gemini API, or `mock` for offline deterministic mode |
| `GEMINI_API_KEY` | Google Gemini API key |
| `JWT_SECRET` | Random secret string for signing HS256 user session JWTs |
