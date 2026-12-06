import { useState } from "react";
import { RotateCcw } from "lucide-react";
import type { Expense, LedgerEntry } from "../types/finance";
import { formatINR, formatShortDate, formatSignedINR } from "../utils/format";

interface TransactionsTableProps {
  expenses: Expense[];
  ledgerEntries: LedgerEntry[];
  defaultView?: "expenses" | "ledger";
  onRevertExpense?: (expenseId: string) => Promise<void>;
}

export function TransactionsTable({
  expenses,
  ledgerEntries,
  defaultView = "expenses",
  onRevertExpense,
}: TransactionsTableProps) {
  const [view, setView] = useState<"expenses" | "ledger">(defaultView);
  const [search, setSearch] = useState("");

  const q = search.trim().toLowerCase();
  const filteredExpenses = expenses.filter(
    (e) =>
      !q ||
      e.description.toLowerCase().includes(q) ||
      e.primary_bucket_name.toLowerCase().includes(q) ||
      (e.merchant ?? "").toLowerCase().includes(q)
  );
  const filteredLedger = ledgerEntries.filter(
    (l) =>
      !q ||
      l.bucket_name.toLowerCase().includes(q) ||
      l.note.toLowerCase().includes(q) ||
      l.entry_type.toLowerCase().includes(q)
  );

  return (
    <div className="card">
      <div
        style={{
          display: "flex",
          flexWrap: "wrap",
          justifyContent: "space-between",
          alignItems: "center",
          gap: 12,
          marginBottom: 14,
        }}
      >
        <div style={{ display: "flex", gap: 8 }}>
          <button
            className={`btn ${view === "expenses" ? "btn-primary" : "btn-secondary"}`}
            onClick={() => setView("expenses")}
          >
            Recent Expenses ({expenses.length})
          </button>
          <button
            className={`btn ${view === "ledger" ? "btn-primary" : "btn-secondary"}`}
            onClick={() => setView("ledger")}
          >
            Immutable Ledger Audit ({ledgerEntries.length})
          </button>
        </div>

        <input
          className="input"
          style={{ maxWidth: 260 }}
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Filter by bucket, note, merchant..."
        />
      </div>

      {view === "expenses" ? (
        filteredExpenses.length === 0 ? (
          <p className="muted" style={{ margin: "12px 0" }}>
            No expenses match your filter yet.
          </p>
        ) : (
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Description</th>
                  <th>Bucket</th>
                  <th>Merchant</th>
                  <th>Status</th>
                  <th>When</th>
                  <th style={{ textAlign: "right" }}>Amount</th>
                  {onRevertExpense && <th style={{ textAlign: "right" }}>Action</th>}
                </tr>
              </thead>
              <tbody>
                {filteredExpenses.map((e) => (
                  <tr key={e.id}>
                    <td style={{ fontWeight: 600 }}>{e.description}</td>
                    <td>
                      {e.primary_bucket_name}
                      {e.payment_mode === "cash" && (
                        <span
                          className="pill"
                          style={{
                            marginLeft: 6,
                            background: "#ecfdf5",
                            color: "#047857",
                          }}
                        >
                          Cash{e.cash_source_label ? ` · ${e.cash_source_label}` : ""}
                        </span>
                      )}
                    </td>
                    <td className="muted">{e.merchant ?? "—"}</td>
                    <td>
                      <span
                        className={`pill ${
                          e.status === "committed"
                            ? "pill-ok"
                            : e.status === "awaiting_fallback"
                            ? "pill-low"
                            : e.status === "reversed"
                            ? "pill-protected"
                            : "pill-empty"
                        }`}
                      >
                        {e.status.replace("_", " ")}
                      </span>
                    </td>
                    <td className="muted">{formatShortDate(e.created_at)}</td>
                    <td className="tabular" style={{ textAlign: "right", fontWeight: 700 }}>
                      {formatINR(e.amount_rupees)}
                    </td>
                    {onRevertExpense && (
                      <td style={{ textAlign: "right" }}>
                        {e.status === "committed" ? (
                          <button
                            type="button"
                            className="btn btn-secondary"
                            style={{ padding: "4px 8px", fontSize: 11.5 }}
                            onClick={() => void onRevertExpense(e.id)}
                            title="Revert this expense back to its bucket(s)"
                          >
                            <RotateCcw size={12} /> Revert
                          </button>
                        ) : (
                          <span className="muted" style={{ fontSize: 11.5 }}>—</span>
                        )}
                      </td>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )
      ) : filteredLedger.length === 0 ? (
        <p className="muted" style={{ margin: "12px 0" }}>
          No ledger entries recorded yet.
        </p>
      ) : (
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>Bucket</th>
                <th>Type</th>
                <th>Note</th>
                <th>When</th>
                <th style={{ textAlign: "right" }}>Delta</th>
                <th style={{ textAlign: "right" }}>Balance After</th>
              </tr>
            </thead>
            <tbody>
              {filteredLedger.map((entry) => (
                <tr key={entry.id}>
                  <td style={{ fontWeight: 600 }}>{entry.bucket_name}</td>
                  <td>
                    <span className="pill pill-protected">
                      {entry.entry_type.replace("_", " ")}
                    </span>
                  </td>
                  <td className="muted">{entry.note}</td>
                  <td className="muted">{formatShortDate(entry.created_at)}</td>
                  <td
                    className="tabular"
                    style={{
                      textAlign: "right",
                      fontWeight: 700,
                      color: entry.delta_rupees >= 0 ? "var(--emerald)" : "var(--rose)",
                    }}
                  >
                    {formatSignedINR(entry.delta_rupees)}
                  </td>
                  <td className="tabular" style={{ textAlign: "right" }}>
                    {formatINR(entry.balance_after_rupees)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
