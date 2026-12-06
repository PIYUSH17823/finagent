import { useState } from "react";
import { Flame, TrendingUp } from "lucide-react";
import type { DashboardAnalytics } from "../types/finance";
import { formatINR } from "../utils/format";

interface DailySpendChartProps {
  analytics: DashboardAnalytics | null;
  days: number;
  onChangeDays: (days: number) => void;
  privacyMode?: boolean;
  compact?: boolean;
}

export function DailySpendChart({
  analytics,
  days,
  onChangeDays,
  privacyMode = false,
  compact = false,
}: DailySpendChartProps) {
  const [selectedIdx, setSelectedIdx] = useState<number | null>(null);

  if (!analytics) {
    return (
      <div className="card animate-in">
        <div className="muted">Loading daily spend analytics...</div>
      </div>
    );
  }

  const series = analytics.daily_series;
  const maxSpent = Math.max(
    1,
    analytics.avg_daily_spend_rupees * 1.25,
    ...series.map((d) => d.spent_rupees)
  );
  const activePoint =
    selectedIdx !== null && series[selectedIdx]
      ? series[selectedIdx]
      : series[series.length - 1];

  const chartHeight = compact ? 132 : 170;
  const avgPctFromBottom = Math.min(
    94,
    Math.max(4, (analytics.avg_daily_spend_rupees / maxSpent) * 100)
  );

  return (
    <div className="card animate-in">
      <div
        style={{
          display: "flex",
          flexWrap: "wrap",
          justifyContent: "space-between",
          alignItems: "center",
          gap: 10,
          marginBottom: 14,
        }}
      >
        <div>
          <div style={{ display: "flex", alignItems: "center", gap: 7 }}>
            <TrendingUp size={16} color="#f97316" />
            <h3 style={{ margin: 0, fontSize: 16 }}>Daily Spend Velocity</h3>
          </div>
          <div className="muted" style={{ fontSize: 12, marginTop: 2 }}>
            Avg{" "}
            <strong className={`tabular ${privacyMode ? "privacy-blur" : ""}`}>
              {formatINR(analytics.avg_daily_spend_rupees)}/day
            </strong>
            {analytics.peak_day_label && analytics.peak_day_rupees > 0 && (
              <>
                {" "}
                · Peak{" "}
                <span className={privacyMode ? "privacy-blur" : ""}>
                  {formatINR(analytics.peak_day_rupees)} ({analytics.peak_day_label})
                </span>
              </>
            )}
          </div>
        </div>

        <div className="segmented-control">
          {[7, 14, 30].map((d) => (
            <button
              key={d}
              type="button"
              className={`seg-btn ${days === d ? "active" : ""}`}
              onClick={() => {
                setSelectedIdx(null);
                onChangeDays(d);
              }}
            >
              {d}D
            </button>
          ))}
        </div>
      </div>

      {/* Selected Day Live Callout Pill */}
      {activePoint && (
        <div
          style={{
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
            padding: "8px 12px",
            borderRadius: 10,
            background: "#f8fafc",
            border: "1px solid var(--border-subtle)",
            marginBottom: 14,
            fontSize: 12,
          }}
        >
          <span style={{ fontWeight: 600 }}>
            {activePoint.label}
            {activePoint.is_weekend ? " (Weekend)" : ""}
          </span>
          <span style={{ display: "flex", alignItems: "center", gap: 10 }}>
            <span className="muted">{activePoint.expense_count} tx</span>
            <strong
              className={`tabular ${privacyMode ? "privacy-blur" : ""}`}
              style={{ color: activePoint.spent_rupees > 0 ? "var(--accent-text)" : "var(--text-muted)" }}
            >
              {formatINR(activePoint.spent_rupees)}
            </strong>
          </span>
        </div>
      )}

      {/* Animated Bar Chart */}
      <div
        style={{
          position: "relative",
          height: chartHeight,
          display: "flex",
          alignItems: "flex-end",
          gap: days >= 30 ? 3 : 6,
          paddingTop: 14,
          paddingBottom: 24,
          borderBottom: "1px solid var(--border-subtle)",
        }}
      >
        {/* Dashed Average Line */}
        {analytics.avg_daily_spend_rupees > 0 && (
          <div
            style={{
              position: "absolute",
              left: 0,
              right: 0,
              bottom: `calc(24px + ${avgPctFromBottom}% * ${(chartHeight - 38) / chartHeight})`,
              borderTop: "1.5px dashed rgba(249, 115, 22, 0.45)",
              pointerEvents: "none",
              zIndex: 1,
            }}
          />
        )}

        {series.map((pt, idx) => {
          const hPct =
            pt.spent_rupees > 0
              ? Math.max(8, Math.round((pt.spent_rupees / maxSpent) * 100))
              : 3;
          const isActive =
            selectedIdx === idx || (selectedIdx === null && idx === series.length - 1);
          const isHigh =
            analytics.avg_daily_spend_rupees > 0 &&
            pt.spent_rupees > analytics.avg_daily_spend_rupees * 1.4;

          return (
            <button
              key={pt.date}
              type="button"
              onMouseEnter={() => setSelectedIdx(idx)}
              onClick={() => setSelectedIdx(idx)}
              title={`${pt.label}: ${formatINR(pt.spent_rupees)} (${pt.expense_count} tx)`}
              style={{
                flex: 1,
                height: "100%",
                background: "transparent",
                border: "none",
                padding: 0,
                cursor: "pointer",
                display: "flex",
                flexDirection: "column",
                justifyContent: "flex-end",
                alignItems: "center",
                position: "relative",
              }}
            >
              <div
                className="chart-bar"
                style={{
                  width: "100%",
                  maxWidth: days >= 30 ? 12 : 24,
                  height: `${hPct}%`,
                  borderRadius: "6px 6px 2px 2px",
                  background:
                    pt.spent_rupees === 0
                      ? "#e5e7eb"
                      : isActive
                      ? "linear-gradient(180deg, #f97316, #ea580c)"
                      : isHigh
                      ? "#fb923c"
                      : pt.is_weekend
                      ? "#fdba74"
                      : "#38bdf8",
                  opacity: pt.spent_rupees === 0 ? 0.55 : isActive ? 1 : 0.85,
                  transform: isActive ? "scaleY(1.03)" : "scaleY(1)",
                }}
              />
              {(days <= 14 || idx % 5 === 0 || idx === series.length - 1) && (
                <span
                  style={{
                    position: "absolute",
                    bottom: -20,
                    fontSize: 10,
                    color: isActive ? "var(--text-primary)" : "var(--text-muted)",
                    fontWeight: isActive ? 700 : 500,
                    whiteSpace: "nowrap",
                  }}
                >
                  {pt.label.split(" ")[0]}
                </span>
              )}
            </button>
          );
        })}
      </div>

      {/* Category Burn Mini-Bars */}
      {!compact && analytics.bucket_spend.some((b) => b.spent_rupees > 0) && (
        <div style={{ marginTop: 16 }}>
          <div style={{ display: "flex", alignItems: "center", gap: 6, fontSize: 12, fontWeight: 700, marginBottom: 8 }}>
            <Flame size={13} color="#ea580c" /> Top Spending Buckets
          </div>
          <div style={{ display: "flex", flexDirection: "column", gap: 7 }}>
            {analytics.bucket_spend
              .filter((b) => b.spent_rupees > 0)
              .slice(0, 4)
              .map((b) => (
                <div key={b.bucket_id} style={{ fontSize: 12 }}>
                  <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 3 }}>
                    <span>{b.bucket_name}</span>
                    <span className={`tabular muted ${privacyMode ? "privacy-blur" : ""}`}>
                      {formatINR(b.spent_rupees)} ({b.share_pct}%)
                    </span>
                  </div>
                  <div className="progress-track" style={{ height: 5, margin: 0 }}>
                    <div
                      className="progress-fill"
                      style={{
                        width: `${Math.min(100, b.share_pct)}%`,
                        background: "linear-gradient(90deg, #f97316, #fb923c)",
                      }}
                    />
                  </div>
                </div>
              ))}
          </div>
        </div>
      )}
    </div>
  );
}
