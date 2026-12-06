import { Eye, EyeOff, Lock, MinusCircle, Pencil, Target } from "lucide-react";
import type { Bucket } from "../types/finance";
import { formatINR, kindMeta } from "../utils/format";

interface BucketGridProps {
  buckets: Bucket[];
  showHidden?: boolean;
  privacyMode?: boolean;
  onQuickSpend: (bucketId: string) => void;
  onEditBucket: (bucket: Bucket) => void;
  onToggleHide: (bucket: Bucket) => Promise<void>;
}

export function BucketGrid({
  buckets,
  showHidden = false,
  privacyMode = false,
  onQuickSpend,
  onEditBucket,
  onToggleHide,
}: BucketGridProps) {
  const visible = showHidden ? buckets : buckets.filter((b) => !b.is_hidden);

  return (
    <div className="bucket-grid">
      {visible.map((b, idx) => {
        const meta = kindMeta[b.kind];
        const barColor =
          b.warning_level === "EMPTY"
            ? "#e11d48"
            : b.warning_level === "LOW"
            ? "#f59e0b"
            : meta.color;

        return (
          <div
            key={b.id}
            className="card card-interactive animate-in"
            style={{
              animationDelay: `${idx * 35}ms`,
              opacity: b.is_hidden ? 0.78 : 1,
            }}
          >
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: 8 }}>
              <div>
                <div style={{ fontWeight: 700, fontSize: 15 }}>
                  {privacyMode && b.kind === "goal" ? "Private Goal" : b.name}
                </div>
                <div style={{ display: "flex", gap: 5, marginTop: 4, flexWrap: "wrap" }}>
                  <span
                    className="pill"
                    style={{ background: meta.tint, color: meta.color }}
                  >
                    {meta.label}
                  </span>
                  {b.is_protected && (
                    <span className="pill pill-protected" title="Protected against casual overflow">
                      <Lock size={10} /> Protected
                    </span>
                  )}
                  {b.is_hidden && (
                    <span className="pill" style={{ background: "#f3f4f6", color: "#4b5563" }}>
                      Hidden
                    </span>
                  )}
                  {b.warning_level !== "NONE" && (
                    <span
                      className={`pill ${
                        b.warning_level === "EMPTY" ? "pill-empty" : "pill-low"
                      }`}
                    >
                      {b.warning_level}
                    </span>
                  )}
                </div>
              </div>

              <div style={{ display: "flex", gap: 5 }}>
                <button
                  className="icon-btn"
                  onClick={() => onEditBucket(b)}
                  title="Edit bucket or goal"
                >
                  <Pencil size={12} />
                </button>
                <button
                  className="icon-btn"
                  onClick={() => void onToggleHide(b)}
                  title={b.is_hidden ? "Unhide" : "Hide from main view"}
                >
                  {b.is_hidden ? <Eye size={12} /> : <EyeOff size={12} />}
                </button>
              </div>
            </div>

            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "baseline", marginTop: 14 }}>
              <div className={`tabular ${privacyMode ? "privacy-blur" : ""}`} style={{ fontSize: 22, fontWeight: 700 }}>
                {formatINR(b.balance_rupees)}
              </div>
              <span className="muted tabular">{b.remaining_pct}% left</span>
            </div>

            <div className="progress-track">
              <div
                className="progress-fill"
                style={{
                  width: `${Math.min(100, b.remaining_pct)}%`,
                  background: barColor,
                }}
              />
            </div>

            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginTop: 8 }}>
              <span className={`muted tabular ${privacyMode ? "privacy-blur" : ""}`} style={{ fontSize: 12 }}>
                Alloc {formatINR(b.allocated_rupees)} · Spent {formatINR(b.spent_rupees)}
              </span>
              <button
                className="btn btn-secondary"
                style={{ padding: "5px 9px", fontSize: 12 }}
                onClick={() => onQuickSpend(b.id)}
              >
                <MinusCircle size={13} /> Spend
              </button>
            </div>

            {b.goal_target_rupees && (
              <div
                style={{
                  marginTop: 12,
                  paddingTop: 10,
                  borderTop: "1px solid var(--border-subtle)",
                  fontSize: 12,
                  color: "#be185d",
                  display: "flex",
                  justifyContent: "space-between",
                  alignItems: "center",
                }}
              >
                <span className={privacyMode ? "privacy-blur" : ""} style={{ display: "inline-flex", alignItems: "center", gap: 5 }}>
                  <Target size={13} /> Target {formatINR(b.goal_target_rupees)}
                </span>
                <strong className="tabular">{b.goal_progress_pct ?? 0}%</strong>
              </div>
            )}
          </div>
        );
      })}
    </div>
  );
}
