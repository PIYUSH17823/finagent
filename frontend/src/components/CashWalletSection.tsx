import { FormEvent, useState } from "react";
import { Banknote, ChevronDown, ChevronUp, PlusCircle } from "lucide-react";
import type { CashLot } from "../types/finance";
import { formatINR, formatShortDate } from "../utils/format";

interface CashWalletSectionProps {
  totalCashRupees: number;
  cashLots: CashLot[];
  privacyMode?: boolean;
  onReceiveCash: (payload: {
    source: string;
    amount_rupees: number;
    purpose?: string;
  }) => Promise<void>;
  onSpendFromCash: (lotId: string) => void;
}

export function CashWalletSection({
  totalCashRupees,
  cashLots,
  privacyMode = false,
  onReceiveCash,
  onSpendFromCash,
}: CashWalletSectionProps) {
  const [showForm, setShowForm] = useState(false);
  const [expandedLotIds, setExpandedLotIds] = useState<Record<string, boolean>>({});
  const [source, setSource] = useState("");
  const [amount, setAmount] = useState("");
  const [purpose, setPurpose] = useState("");
  const [busy, setBusy] = useState(false);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    try {
      await onReceiveCash({
        source,
        amount_rupees: Number(amount),
        purpose: purpose || undefined,
      });
      setSource("");
      setAmount("");
      setPurpose("");
      setShowForm(false);
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="animate-in" style={{ marginBottom: 22 }}>
      <div
        style={{
          display: "flex",
          flexWrap: "wrap",
          justifyContent: "space-between",
          alignItems: "center",
          gap: 10,
          marginBottom: 12,
        }}
      >
        <div>
          <h2 style={{ margin: 0, fontSize: 16, display: "flex", alignItems: "center", gap: 7 }}>
            <Banknote size={17} color="#059669" /> Cash in Hand &amp; Source Trace (
            <span className={`tabular ${privacyMode ? "privacy-blur" : ""}`}>
              {formatINR(totalCashRupees)}
            </span>
            )
          </h2>
          <div className="muted" style={{ fontSize: 12 }}>
            Track cash from friends, family, or ATMs separately from bank salary buckets
          </div>
        </div>

        <button
          type="button"
          className="btn btn-emerald"
          style={{ padding: "6px 11px", fontSize: 12 }}
          onClick={() => setShowForm((v) => !v)}
        >
          <PlusCircle size={13} /> Receive Cash
        </button>
      </div>

      {showForm && (
        <form onSubmit={handleSubmit} className="card" style={{ marginBottom: 14 }}>
          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(170px, 1fr))", gap: 10 }}>
            <div className="field" style={{ marginBottom: 0 }}>
              <label>Received From / Source</label>
              <input
                className="input"
                value={source}
                onChange={(e) => setSource(e.target.value)}
                placeholder="e.g. Rahul, Dad, ATM"
                required
              />
            </div>
            <div className="field" style={{ marginBottom: 0 }}>
              <label>Amount (₹)</label>
              <input
                className="input tabular"
                type="number"
                inputMode="decimal"
                min="1"
                step="0.01"
                value={amount}
                onChange={(e) => setAmount(e.target.value)}
                placeholder="2000"
                required
              />
            </div>
            <div className="field" style={{ marginBottom: 0 }}>
              <label>Purpose (optional)</label>
              <input
                className="input"
                value={purpose}
                onChange={(e) => setPurpose(e.target.value)}
                placeholder="Dinner split / Bike service"
              />
            </div>
          </div>
          <div style={{ display: "flex", gap: 8, marginTop: 12 }}>
            <button type="submit" className="btn btn-primary" disabled={busy}>
              {busy ? "Saving..." : "Add Cash Lot"}
            </button>
            <button
              type="button"
              className="btn btn-secondary"
              onClick={() => setShowForm(false)}
            >
              Cancel
            </button>
          </div>
        </form>
      )}

      {cashLots.length === 0 ? (
        <div className="card muted" style={{ fontSize: 13 }}>
          No physical cash received yet. Click <strong>Receive Cash</strong> or tell JARVIS{" "}
          <em>“Got ₹2,000 cash from Rahul”</em>.
        </div>
      ) : (
        <div className="bucket-grid">
          {cashLots.map((lot) => {
            const expanded = !!expandedLotIds[lot.id];
            const activeUsages = lot.usages.filter((u) => u.status !== "reversed");
            return (
              <div
                key={lot.id}
                className="card card-interactive"
                style={{ borderColor: lot.remaining_rupees > 0 ? "#a7f3d0" : "var(--border-subtle)" }}
              >
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: 8 }}>
                  <div>
                    <div style={{ fontWeight: 700, fontSize: 15 }}>Cash · {lot.source}</div>
                    {lot.purpose && (
                      <div className="muted" style={{ fontSize: 12 }}>
                        {lot.purpose}
                      </div>
                    )}
                  </div>
                  {lot.remaining_rupees > 0 ? (
                    <button
                      type="button"
                      className="btn btn-secondary"
                      style={{ padding: "4px 9px", fontSize: 11.5 }}
                      onClick={() => onSpendFromCash(lot.id)}
                    >
                      Spend
                    </button>
                  ) : (
                    <span className="pill pill-empty">Spent</span>
                  )}
                </div>

                <div style={{ display: "flex", justifyContent: "space-between", marginTop: 12 }}>
                  <strong
                    className={`tabular ${privacyMode ? "privacy-blur" : ""}`}
                    style={{ fontSize: 21, color: lot.remaining_rupees > 0 ? "var(--emerald)" : "var(--text-muted)" }}
                  >
                    {formatINR(lot.remaining_rupees)}
                  </strong>
                  <span className="muted tabular">of {formatINR(lot.initial_rupees)}</span>
                </div>

                <div className="progress-track">
                  <div
                    className="progress-fill"
                    style={{
                      width: `${Math.min(100, lot.remaining_pct)}%`,
                      background: lot.remaining_rupees > 0 ? "#10b981" : "#9ca3af",
                    }}
                  />
                </div>

                <button
                  type="button"
                  onClick={() =>
                    setExpandedLotIds((prev) => ({ ...prev, [lot.id]: !expanded }))
                  }
                  style={{
                    background: "transparent",
                    border: "none",
                    padding: "4px 0 0",
                    color: "var(--accent-text)",
                    fontSize: 12,
                    fontWeight: 600,
                    cursor: "pointer",
                    display: "inline-flex",
                    alignItems: "center",
                    gap: 4,
                  }}
                >
                  Where it went ({activeUsages.length} items)
                  {expanded ? <ChevronUp size={13} /> : <ChevronDown size={13} />}
                </button>

                {expanded && (
                  <div
                    style={{
                      marginTop: 8,
                      paddingTop: 8,
                      borderTop: "1px solid var(--border-subtle)",
                      display: "flex",
                      flexDirection: "column",
                      gap: 6,
                      fontSize: 12,
                    }}
                  >
                    {lot.usages.length === 0 ? (
                      <span className="muted">Untouched so far.</span>
                    ) : (
                      lot.usages.map((u) => (
                        <div
                          key={u.entry_id}
                          style={{
                            display: "flex",
                            justifyContent: "space-between",
                            alignItems: "center",
                            opacity: u.status === "reversed" ? 0.55 : 1,
                          }}
                        >
                          <div>
                            <div style={{ fontWeight: 600 }}>
                              {u.description}
                              {u.status === "reversed" ? " (reverted)" : ""}
                            </div>
                            <div className="muted" style={{ fontSize: 11 }}>
                              {u.category_name ?? "Cash"} · {formatShortDate(u.created_at)}
                            </div>
                          </div>
                          <strong className={`tabular ${privacyMode ? "privacy-blur" : ""}`}>
                            {formatINR(u.amount_rupees)}
                          </strong>
                        </div>
                      ))
                    )}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}
    </section>
  );
}
