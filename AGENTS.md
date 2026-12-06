# AGENTS.md — Working Conventions for FinAgent

## Architecture Rules
1. **Money math is deterministic**: Store and compute all currency amounts in integer **paise** (`1 INR = 100 paise`) via `app/core/money.py`. Never use floats for ledger calculations or let an LLM compute balances.
2. **Agents never mutate SQL directly**: AI agents (Phase 2+) must invoke typed tools in `app/tools/`, which delegate to `app/services/`.
3. **Immutable audit log**: Every balance change must write a `LedgerEntry` row inside the same DB transaction.
4. **Human-in-the-Loop (HITL) overflow**: Never let a bucket balance go negative. Insufficient-balance expenses enter `AWAITING_FALLBACK` (`PendingOverflow`) until the user picks fallback bucket(s) or cancels.

## Verification Commands
- **Backend tests**:
  ```powershell
  cd backend
  .\.venv\Scripts\pytest.exe -v
  ```
- **Frontend typecheck & build**:
  ```powershell
  cd frontend
  npm run build
  ```
