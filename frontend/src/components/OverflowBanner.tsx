import { AlertTriangle, Lock, ShieldAlert, XCircle } from "lucide-react";
import type { PendingOverflow } from "../types/finance";
import { formatINR } from "../utils/format";

interface OverflowBannerProps {
  overflows: PendingOverflow[];
  onResolve: (pendingId: string, bucketId: string, shortfall: number) => Promise<void>;
  onCancel: (pendingId: string) => Promise<void>;
}

export function OverflowBanner({
  overflows,
  onResolve,
  onCancel,
}: OverflowBannerProps) {
  if (overflows.length === 0) return null;

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 12, marginBottom: 20 }}>
      {overflows.map((po) => (
        <div key={po.pending_overflow_id} className="alert alert-warn" style={{ marginBottom: 0 }}>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: 12 }}>
            <div>
              <div style={{ display: "flex", alignItems: "center", gap: 8, fontWeight: 700, fontSize: 15 }}>
                <AlertTriangle size={18} /> Human-in-the-Loop Decision Required · Shortfall{" "}
                <span className="tabular">{formatINR(po.shortfall_rupees)}</span>
              </div>
              <p style={{ margin: "6px 0 12px" }}>
                <strong>{po.description}</strong> ({formatINR(po.amount_rupees)}) exceeds{" "}
                <strong>{po.primary_bucket_name}</strong> (only{" "}
                {formatINR(po.primary_available_rupees)} left). Choose which bucket should cover
                the remaining <strong>{formatINR(po.shortfall_rupees)}</strong>:
              </p>
            </div>
            <button
              className="btn btn-danger"
              onClick={() => void onCancel(po.pending_overflow_id)}
              title="Cancel this expense without changing balances"
            >
              <XCircle size={14} /> Cancel
            </button>
          </div>

          <div style={{ display: "flex", flexWrap: "wrap", gap: 8 }}>
            {po.suggested_fallbacks
              .filter((f) => f.can_cover_full)
              .map((fb, idx) => (
                <button
                  key={fb.bucket_id}
                  className={idx === 0 && !fb.is_protected ? "btn btn-primary" : "btn btn-secondary"}
                  onClick={() =>
                    void onResolve(
                      po.pending_overflow_id,
                      fb.bucket_id,
                      po.shortfall_rupees
                    )
                  }
                >
                  {fb.is_protected && <Lock size={12} />}
                  Deduct from {fb.bucket_name} ({formatINR(fb.available_rupees)} left)
                  {idx === 0 && !fb.is_protected && (
                    <span className="pill pill-ok" style={{ marginLeft: 4 }}>
                      Recommended
                    </span>
                  )}
                </button>
              ))}
            {po.suggested_fallbacks.filter((f) => f.can_cover_full).length === 0 && (
              <span className="muted" style={{ display: "inline-flex", alignItems: "center", gap: 6 }}>
                <ShieldAlert size={14} /> No single bucket has enough funds for the shortfall.
                Allocate more income or cancel this expense.
              </span>
            )}
          </div>
        </div>
      ))}
    </div>
  );
}
