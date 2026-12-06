# AI Backend Engineer Learning Notes

## Phase 1: Deterministic Financial Ledger & HITL State Machine

### 1. Never Let an LLM Do Money Math
- **What we built**: [`money.py`](backend/app/core/money.py) converts every rupee value to integer **paise** (`1 INR = 100 paise`) via `Decimal` with `ROUND_HALF_UP`.
- **Why it matters in AI backends**: LLMs hallucinate floating-point arithmetic (`₹1,250.30 - ₹450.15`), and Python `float` introduces binary rounding drift (`0.1 + 0.2 != 0.3`). Keeping all balances in integer paise inside PostgreSQL/SQLite guarantees exact balances.

### 2. Immutable Ledger Entries (`LedgerEntry`) = Auditability + Invariants
- Instead of only mutating `bucket.balance_paise`, every change appends an immutable [`LedgerEntry`](backend/app/models/ledger.py) (`allocation`, `debit`, `fallback_debit`, `transfer_out`, `transfer_in`) with `delta_paise` and `balance_after_paise`.
- [`verify_ledger_invariants`](backend/app/services/ledger_service.py) proves at any moment that `SUM(delta_paise) == bucket.balance_paise` and no bucket ever goes negative.

### 3. Designing for Human-in-the-Loop (HITL) Before Adding AI
- When `Fuel` has ₹150 left and you try to log ₹500, [`record_expense`](backend/app/services/ledger_service.py) creates an `Expense` in `AWAITING_FALLBACK` plus a `PendingOverflow` checkpoint, ranks candidate fallback buckets (putting unprotected flexible buckets before protected goals like `Ring for GF` and `Parents`), and asks the user which bucket should cover the shortfall.

---

## Phase 2: Multi-Agent Orchestration, Tool Calling & Guardrails

### 1. Function Calling vs. Single-Shot JSON Extraction
- In single-shot extraction (like parsing a resume PDF once), the LLM just outputs JSON.
- In an **agentic backend**, the LLM chooses **which backend capability (tool)** to invoke based on user intent and live database context (`list_buckets`, `record_expense`, `allocate_income`, `resolve_overflow`, `get_spending_snapshot`), and the backend executes deterministic code on the database.

### 2. Multi-Agent Separation of Concerns (`Orchestrator` → `IntakeAgent` → `GuardAgent`)
- **`IntakeAgent`** ([intake_agent.py](backend/app/agents/intake_agent.py)): Understands messy human text (*"Spent 450 on petrol at IndianOil"*) and maps it to a typed tool call.
- **`FinanceTools`** ([finance_tools.py](backend/app/tools/finance_tools.py)): Strict boundary layer; validates bucket names/slugs and delegates to `ledger_service.py`.
- **`GuardAgent`** ([guard_agent.py](backend/app/agents/guard_agent.py)): Post-tool policy layer that checks `LOW`/`EMPTY` thresholds and pauses execution into HITL mode (`NEEDS_FALLBACK`) whenever funds are insufficient.
- **`Orchestrator`** ([orchestrator.py](backend/app/agents/orchestrator.py)): Coordinates the loop and records `ToolCallTrace` latency + arguments so every agent decision is observable.

### 3. Dual Mock + Live Gemini Parity
- Setting `AGENT_MODE=mock` runs the exact same `Orchestrator -> Tools -> Guard` pipeline using deterministic rules so `pytest` runs fast, offline, and free—while switching `AGENT_MODE=gemini` + `GEMINI_API_KEY` swaps only the planner inside `IntakeAgent` to live Gemini `FunctionDeclaration` tool calling.

### 4. Voice Agent Architecture (Single-Hop Multimodal vs. Legacy STT + LLM)
- **Legacy voice pipeline**: Audio -> Whisper STT -> Text -> LLM -> Tool Call (2 network hops, higher latency).
- **Modern multimodal pipeline** ([intake_agent.py](backend/app/agents/intake_agent.py) `plan_action_from_audio` + `/api/v1/agent/voice`): Passes audio bytes (`audio/webm`) directly to Gemini (`types.Part.from_bytes`) with `GEMINI_TOOL_DECLARATIONS` so the model understands Indian-English/Hinglish speech and emits the tool call in **one hop**.
- **Client hybrid** ([useVoiceAgent.ts](frontend/src/hooks/useVoiceAgent.ts)): Uses browser `SpeechRecognition` (`en-IN`) when available for instant zero-cost live transcripts, `MediaRecorder` -> `/agent/voice` when raw audio upload is used, and `speechSynthesis` TTS so the agent speaks balances and HITL prompts back to you hands-free.

### 5. Dual-Axis Ledger: Cash Lots vs. Category Buckets
- Physical cash received from someone (e.g. `CashLot` from `"Rahul"` or `"Dad"`) is tracked separately from bank/UPI salary buckets via [`cash_service.py`](backend/app/services/cash_service.py) and `CashLedgerEntry`.
- When you spend cash (`payment_mode="cash"`), the system deducts from the named `CashLot` (or oldest-first FIFO), leaves your bank buckets intact, tags the category (`Fuel`, `Normal Expense`) for charts/Phase 3 analytics, and supports full compensating `REVERSAL` entries if undone.

---

## Phase 3: Behavioral Pattern Learning, Semantic Memory & `CoachAgent`

### 1. Grounded Analytics + RAG (Why Never Ask an LLM to "Look at Raw Rows")
- Asking an LLM to average 100 transactions causes math hallucinations. Instead, [`analytics_service.py`](backend/app/services/analytics_service.py) deterministically computes weekday vs. weekend spend ratios, recurring merchant leaks, bucket runway days, and required monthly savings pace (`Ring for GF`), and passes **verified JSON facts** to `CoachAgent`.

### 2. Semantic Pattern Memory (`PatternMemory` + Embeddings)
- Every committed expense is automatically embedded into [`pattern_store.py`](backend/app/memory/pattern_store.py) (Gemini `text-embedding-004` in live mode; deterministic 128-dim hashed token+3-gram vector offline).
- Reverted mistakes automatically remove their `PatternMemory` row so rolled-back entries never distort your learned habits.
