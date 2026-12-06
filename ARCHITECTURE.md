# FinAgent Architecture

## System Overview (Phase 1 + Phase 2)

```text
  PC / Phone React UI (Vite + TS)
        │
        ├── REST Forms ──────────────┐
        │                            ▼
        └── Agent Chat (/agent/chat) ──► Orchestrator (app/agents/orchestrator.py)
                                            │
                                            ├── 1. IntakeAgent (Gemini Function Calling / Mock NLP)
                                            │      └─ Picks typed tool + structured args
                                            │
                                            ├── 2. FinanceTools (app/tools/finance_tools.py)
                                            │      └─ Calls deterministic ledger_service.py
                                            │         (Integer paise + Immutable LedgerEntry)
                                            │
                                            └── 3. GuardAgent (app/agents/guard_agent.py)
                                                   ├─ LOW / EMPTY bucket warnings
                                                   └─ HITL PendingOverflow checkpoint
```

## Key Architectural Boundaries

1. **No LLM Arithmetic**: LLMs classify descriptions, map bucket names, and choose tools. All balances live in SQL (`BigInteger` paise) and mutate only via `app/services/ledger_service.py`.
2. **Typed Tool Contract**: `app/tools/finance_tools.py` exposes strict parameter schemas both for Google Gemini (`FunctionDeclaration`) and offline mock execution.
3. **Interruptible HITL Checkpoints**: When an expense exceeds its bucket balance, `record_expense` writes an `AWAITING_FALLBACK` row (`PendingOverflow`). Neither the UI nor the AI agent ever guesses or silently drains protected buckets (`Parents`, `Mutual Funds`, `Ring for GF`).
4. **Traceable Execution**: Every `/api/v1/agent/chat` response returns `tool_traces` showing each agent hop, tool arguments, and latency in milliseconds.
