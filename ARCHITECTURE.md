# FinAgent Architecture

## System Overview (Phase 1 → Phase 3)

```text
  PC / Phone React UI (Vite + TS + JARVIS Voice Orb)
        │
        ├── REST Forms (/buckets, /cash, /expenses, /insights) ──┐
        │                                                        ▼
        └── Voice & Chat (/agent/chat, /agent/voice) ──► Orchestrator (app/agents/orchestrator.py)
                                                            │
                                                            ├── 1. IntakeAgent / VoiceIntakeAgent
                                                            │      └─ Maps text or audio -> typed tool
                                                            │
                                                            ├── 2. FinanceTools (app/tools/finance_tools.py)
                                                            │      ├─ ledger_service.py (Integer paise + Reversals)
                                                            │      ├─ cash_service.py (CashLots + FIFO)
                                                            │      └─ coach_agent.py (Analytics + PatternMemory)
                                                            │
                                                            └── 3. GuardAgent (app/agents/guard_agent.py)
                                                                   ├─ LOW / EMPTY bucket warnings
                                                                   └─ HITL PendingOverflow checkpoint
```

## Key Architectural Boundaries

1. **No LLM Arithmetic**: LLMs classify descriptions, map bucket names, and synthesize verified figures. All balances live in SQL (`BigInteger` paise) and mutate only via `ledger_service.py` and `cash_service.py`.
2. **Dual-Axis Tracking**: Physical cash (`CashLot`) is tracked independently from bank salary buckets while preserving category tags for analytics.
3. **Hybrid Analytics + Semantic Memory (Phase 3)**: Deterministic SQL detects weekend spikes, recurring leaks, and goal pace (`analytics_service.py`), while `PatternMemory` (`pattern_store.py`) indexes committed expenses for cosine similarity recall.
4. **Compensating Reversals**: Mistakes never delete history—`revert_expense` writes immutable `REVERSAL` entries across all touched buckets or cash lots and removes the reverted expense from pattern memory.
