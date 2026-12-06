# Architecture Decision Records (ADRs)

## ADR-001: Integer Paise Instead of Float or LLM Math
- **Context**: Personal finance ledgers fail silently under binary float rounding (`0.1 + 0.2`) or LLM arithmetic hallucinations.
- **Decision**: Convert all rupee inputs at the boundary using `Decimal(..., ROUND_HALF_UP) * 100` (`app/core/money.py`) and store `BigInteger` paise in SQL.
- **Consequence**: `SUM(LedgerEntry.delta_paise) == Bucket.balance_paise` holds as an exact mathematical invariant.

## ADR-002: Explicit `PendingOverflow` State for Insufficient Funds
- **Context**: When a flexible bucket like `Fuel` runs out mid-month, the user wants a warning and a choice of where to deduct the shortfall.
- **Decision**: Model insufficient funds as an explicit `ExpenseStatus.AWAITING_FALLBACK` + `PendingOverflow` record rather than throwing `400` or allowing negative balances.
- **Consequence**: Both the REST UI and future Phase 2 AI agents share the exact same interruptible HITL workflow.

## ADR-003: Sync SQLAlchemy 2.0 + Dual SQLite/PostgreSQL Target
- **Context**: Local development on Windows needs zero-friction startup without Docker/Postgres installed, while production Cloud Run targets PostgreSQL.
- **Decision**: Use SQLAlchemy 2.0 `Session` (`sqlite:///./finagent.db` locally; `postgresql+psycopg2://...` in production).
- **Consequence**: Avoids Python 3.14 Windows `aiosqlite` event-loop hangs while keeping identical ORM models and migrations-ready schemas.
