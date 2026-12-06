import { FormEvent, useEffect, useState } from "react";
import {
  AlertTriangle,
  Brain,
  CheckCircle2,
  Flame,
  Lightbulb,
  Search,
  Sparkles,
  Target,
  TrendingUp,
} from "lucide-react";
import { api } from "../api/client";
import type { CoachingReport, MemoryMatch } from "../types/finance";
import { formatINR } from "../utils/format";

interface InsightsPanelProps {
  privacyMode?: boolean;
  onAskCoach?: () => void;
}

export function InsightsPanel({
  privacyMode = false,
  onAskCoach,
}: InsightsPanelProps) {
  const [report, setReport] = useState<CoachingReport | null>(null);
  const [days, setDays] = useState(30);
  const [loading, setLoading] = useState(true);

  const [memQuery, setMemQuery] = useState("");
  const [memMatches, setMemMatches] = useState<MemoryMatch[]>([]);
  const [searching, setSearching] = useState(false);
  const [searchedOnce, setSearchedOnce] = useState(false);

  useEffect(() => {
    let active = true;
    setLoading(true);
    api
      .getInsights(days)
      .then((data) => {
        if (active) setReport(data);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [days]);

  async function handleMemorySearch(e: FormEvent) {
    e.preventDefault();
    const q = memQuery.trim();
    if (!q) return;
    setSearching(true);
    setSearchedOnce(true);
    try {
      const res = await api.searchMemory(q, 5);
      setMemMatches(res);
    } finally {
      setSearching(false);
    }
  }

  if (loading && !report) {
    return (
      <div className="card">
        <p className="muted">CoachAgent is analyzing your spending patterns...</p>
      </div>
    );
  }

  if (!report) return null;

  const maxWeekVal = Math.max(1, report.weekday_avg_rupees, report.weekend_avg_rupees);

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 18 }}>
      {/* Coach Hero Card */}
      <div
        className="card animate-in"
        style={{
          background: "linear-gradient(135deg, #18181b 0%, #27272a 100%)",
          color: "#ffffff",
          border: "none",
        }}
      >
        <div
          style={{
            display: "flex",
            flexWrap: "wrap",
            justifyContent: "space-between",
            alignItems: "center",
            gap: 12,
          }}
        >
          <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
            <div className="brand-mark">
              <Brain size={18} />
            </div>
            <div>
              <div style={{ fontSize: 12, color: "#fdba74", fontWeight: 700 }}>
                COACH AGENT · {report.memory_count} INDEXED MEMORIES
              </div>
              <h2 style={{ margin: "2px 0 0", fontSize: 18, color: "#ffffff" }}>
                {report.headline}
              </h2>
            </div>
          </div>

          <div style={{ display: "flex", gap: 8, alignItems: "center" }}>
            <div className="segmented-control" style={{ background: "rgba(255,255,255,0.12)" }}>
              {[7, 30, 90].map((d) => (
                <button
                  key={d}
                  type="button"
                  className={`seg-btn ${days === d ? "active" : ""}`}
                  style={{ color: days === d ? "#c2410c" : "#e4e4e7" }}
                  onClick={() => setDays(d)}
                >
                  {d}D
                </button>
              ))}
            </div>
            {onAskCoach && (
              <button type="button" className="btn btn-primary" onClick={onAskCoach}>
                <Sparkles size={14} /> Ask Coach
              </button>
            )}
          </div>
        </div>
      </div>

      {/* Recommendations Grid */}
      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(260px, 1fr))", gap: 14 }}>
        {report.recommendations.map((tip, idx) => {
          const Icon =
            tip.severity === "alert"
              ? AlertTriangle
              : tip.severity === "win"
              ? CheckCircle2
              : Lightbulb;
          const border =
            tip.severity === "alert"
              ? "#fde68a"
              : tip.severity === "win"
              ? "#bbf7d0"
              : "#fed7aa";
          const bg =
            tip.severity === "alert"
              ? "#fffbeb"
              : tip.severity === "win"
              ? "#f0fdf4"
              : "#fff7ed";
          const accent =
            tip.severity === "alert"
              ? "#b45309"
              : tip.severity === "win"
              ? "#15803d"
              : "#c2410c";

          return (
            <div
              key={`${tip.title}-${idx}`}
              className="card animate-in"
              style={{ borderColor: border, background: bg, padding: 16 }}
            >
              <div style={{ display: "flex", alignItems: "center", gap: 8, color: accent, fontWeight: 700, fontSize: 14 }}>
                <Icon size={16} /> {tip.title}
              </div>
              <p style={{ margin: "8px 0 0", fontSize: 13, color: "#374151", lineHeight: 1.5 }}>
                {tip.detail}
              </p>
              {tip.potential_monthly_savings_rupees && tip.potential_monthly_savings_rupees > 0 && (
                <div
                  className={`tabular ${privacyMode ? "privacy-blur" : ""}`}
                  style={{ marginTop: 8, fontSize: 12, fontWeight: 700, color: accent }}
                >
                  Potential savings: ~{formatINR(tip.potential_monthly_savings_rupees)}/mo
                </div>
              )}
            </div>
          );
        })}
      </div>

      {/* Weekend Spike + Runway & Goal Pace */}
      <div className="overview-split" style={{ marginBottom: 0 }}>
        <div className="card animate-in">
          <h3 style={{ marginTop: 0, fontSize: 15, display: "flex", alignItems: "center", gap: 7 }}>
            <TrendingUp size={16} color="#f97316" /> Weekday vs. Weekend Spend
          </h3>
          <div style={{ display: "flex", flexDirection: "column", gap: 12, marginTop: 12 }}>
            <div>
              <div style={{ display: "flex", justifyContent: "space-between", fontSize: 13 }}>
                <span>Weekday Average</span>
                <strong className={`tabular ${privacyMode ? "privacy-blur" : ""}`}>
                  {formatINR(report.weekday_avg_rupees)}/day
                </strong>
              </div>
              <div className="progress-track">
                <div
                  className="progress-fill"
                  style={{
                    width: `${Math.round((report.weekday_avg_rupees / maxWeekVal) * 100)}%`,
                    background: "#38bdf8",
                  }}
                />
              </div>
            </div>

            <div>
              <div style={{ display: "flex", justifyContent: "space-between", fontSize: 13 }}>
                <span>
                  Weekend Average{" "}
                  {report.weekend_spike_ratio > 1.2 && (
                    <span className="pill pill-low" style={{ marginLeft: 4 }}>
                      {report.weekend_spike_ratio}x
                    </span>
                  )}
                </span>
                <strong className={`tabular ${privacyMode ? "privacy-blur" : ""}`}>
                  {formatINR(report.weekend_avg_rupees)}/day
                </strong>
              </div>
              <div className="progress-track">
                <div
                  className="progress-fill"
                  style={{
                    width: `${Math.round((report.weekend_avg_rupees / maxWeekVal) * 100)}%`,
                    background: "#f97316",
                  }}
                />
              </div>
            </div>
          </div>

          {report.merchant_leaks.length > 0 && (
            <div style={{ marginTop: 18, paddingTop: 14, borderTop: "1px solid var(--border-subtle)" }}>
              <div style={{ fontSize: 13, fontWeight: 700, display: "flex", alignItems: "center", gap: 6, marginBottom: 10 }}>
                <Flame size={14} color="#ea580c" /> Recurring Merchant Leaks
              </div>
              <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
                {report.merchant_leaks.map((m) => (
                  <div
                    key={m.merchant_or_item}
                    style={{ display: "flex", justifyContent: "space-between", fontSize: 13 }}
                  >
                    <span>
                      <strong>{m.merchant_or_item}</strong>{" "}
                      <span className="muted">
                        ({m.tx_count}x · {m.primary_category})
                      </span>
                    </span>
                    <strong className={`tabular ${privacyMode ? "privacy-blur" : ""}`}>
                      {formatINR(m.total_spent_rupees)}
                    </strong>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>

        <div className="card animate-in">
          <h3 style={{ marginTop: 0, fontSize: 15, display: "flex", alignItems: "center", gap: 7 }}>
            <Target size={16} color="#059669" /> Runway &amp; Goal Pace
          </h3>

          <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
            {report.bucket_runways.map((rw) => (
              <div
                key={rw.bucket_id}
                style={{
                  display: "flex",
                  justifyContent: "space-between",
                  alignItems: "center",
                  padding: "8px 10px",
                  borderRadius: 10,
                  background: "#f8fafc",
                  border: "1px solid var(--border-subtle)",
                  fontSize: 13,
                }}
              >
                <div>
                  <strong>{rw.bucket_name}</strong>
                  <div className={`muted tabular ${privacyMode ? "privacy-blur" : ""}`} style={{ fontSize: 11.5 }}>
                    {formatINR(rw.balance_rupees)} left · {formatINR(rw.daily_burn_rupees)}/day burn
                  </div>
                </div>
                <span
                  className={`pill ${
                    rw.status === "CRITICAL"
                      ? "pill-empty"
                      : rw.status === "WATCH"
                      ? "pill-low"
                      : "pill-ok"
                  }`}
                >
                  {rw.estimated_days_left !== null ? `~${rw.estimated_days_left}d left` : "Healthy"}
                </span>
              </div>
            ))}

            {report.goal_paces.map((gp) => (
              <div
                key={gp.bucket_id}
                style={{
                  display: "flex",
                  justifyContent: "space-between",
                  alignItems: "center",
                  padding: "8px 10px",
                  borderRadius: 10,
                  background: "#fff7ed",
                  border: "1px solid #fed7aa",
                  fontSize: 13,
                }}
              >
                <div>
                  <strong>{privacyMode ? "Private Goal" : gp.goal_name}</strong>
                  <div className={`muted tabular ${privacyMode ? "privacy-blur" : ""}`} style={{ fontSize: 11.5 }}>
                    {gp.progress_pct}% of {formatINR(gp.target_rupees)}
                    {gp.required_monthly_rupees
                      ? ` · Need ${formatINR(gp.required_monthly_rupees)}/mo`
                      : ""}
                  </div>
                </div>
                <span className={`pill ${gp.status === "BEHIND" ? "pill-low" : "pill-ok"}`}>
                  {gp.status.replace("_", " ")}
                </span>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Semantic Pattern Memory Search */}
      <div className="card animate-in">
        <h3 style={{ marginTop: 0, fontSize: 15, display: "flex", alignItems: "center", gap: 7 }}>
          <Search size={16} color="#f97316" /> Semantic Spending Memory Search
        </h3>
        <div className="muted" style={{ fontSize: 12, marginBottom: 10 }}>
          Search your indexed expense memories &amp; past coaching notes by topic (e.g. “Swiggy”, “petrol”, “weekend”).
        </div>

        <form onSubmit={handleMemorySearch} style={{ display: "flex", gap: 8 }}>
          <input
            className="input"
            value={memQuery}
            onChange={(e) => setMemQuery(e.target.value)}
            placeholder="Search spending memory..."
          />
          <button type="submit" className="btn btn-primary" disabled={searching || !memQuery.trim()}>
            {searching ? "..." : "Recall"}
          </button>
        </form>

        {searchedOnce && (
          <div style={{ marginTop: 12, display: "flex", flexDirection: "column", gap: 8 }}>
            {memMatches.length === 0 ? (
              <div className="muted" style={{ fontSize: 12.5 }}>
                No matching spending memories found for “{memQuery}”.
              </div>
            ) : (
              memMatches.map((m) => (
                <div
                  key={m.id}
                  style={{
                    padding: "9px 12px",
                    borderRadius: 10,
                    background: "#f8fafc",
                    border: "1px solid var(--border-subtle)",
                    fontSize: 12.5,
                    display: "flex",
                    justifyContent: "space-between",
                    gap: 10,
                  }}
                >
                  <span>{m.content}</span>
                  <span className="pill pill-ok tabular">
                    {Math.round(m.similarity * 100)}%
                  </span>
                </div>
              ))
            )}
          </div>
        )}
      </div>
    </div>
  );
}
