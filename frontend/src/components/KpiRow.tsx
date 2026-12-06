import { ArrowDownRight, ShieldCheck, Target, Wallet } from "lucide-react";
import type { DashboardSummary } from "../types/finance";
import { formatINR } from "../utils/format";

interface KpiRowProps {
  summary: DashboardSummary;
  privacyMode?: boolean;
}

export function KpiRow({ summary, privacyMode = false }: KpiRowProps) {
  const spentPct =
    summary.total_allocated_rupees > 0
      ? Math.round((summary.total_spent_rupees / summary.total_allocated_rupees) * 100)
      : 0;
  const remainingPct = Math.max(0, 100 - spentPct);

  const visibleGoals = summary.buckets.filter(
    (b) => !b.is_hidden && (b.kind === "goal" || b.goal_target_rupees !== null)
  );
  const totalGoalSaved = visibleGoals.reduce((sum, g) => sum + g.balance_rupees, 0);
  const totalGoalTarget = visibleGoals.reduce(
    (sum, g) => sum + (g.goal_target_rupees ?? 0),
    0
  );
  const combinedPct =
    totalGoalTarget > 0
      ? Math.min(100, Math.round((totalGoalSaved / totalGoalTarget) * 100))
      : 0;

  return (
    <section className="kpi-grid">
      <div className="card animate-in">
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
          <span className="muted">Total Allocated</span>
          <Wallet size={16} color="#4b5563" />
        </div>
        <div className={`metric-lg tabular ${privacyMode ? "privacy-blur" : ""}`}>
          {formatINR(summary.total_allocated_rupees)}
        </div>
        <div className="muted" style={{ marginTop: 4 }}>
          Across {summary.buckets.length} buckets
        </div>
      </div>

      <div className="card animate-in" style={{ animationDelay: "40ms" }}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
          <span className="muted">Available Liquidity</span>
          <ShieldCheck size={16} color="#059669" />
        </div>
        <div className={`metric-lg tabular ${privacyMode ? "privacy-blur" : ""}`} style={{ color: "var(--emerald)" }}>
          {formatINR(summary.total_balance_rupees)}
        </div>
        <div className="muted" style={{ marginTop: 4 }}>
          {remainingPct}% intact ·{" "}
          <span className={privacyMode ? "privacy-blur" : ""}>
            {formatINR(summary.total_cash_rupees)} cash in hand
          </span>
        </div>
      </div>

      <div className="card animate-in" style={{ animationDelay: "80ms" }}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
          <span className="muted">Total Spent</span>
          <ArrowDownRight size={16} color="#f97316" />
        </div>
        <div className={`metric-lg tabular ${privacyMode ? "privacy-blur" : ""}`} style={{ color: "var(--accent-text)" }}>
          {formatINR(summary.total_spent_rupees)}
        </div>
        <div className="muted" style={{ marginTop: 4 }}>
          {spentPct}% burn rate · {summary.recent_expenses.length} expenses
        </div>
      </div>

      <div
        className="card animate-in"
        style={{
          animationDelay: "120ms",
          borderColor: "rgba(249, 115, 22, 0.28)",
          background: "linear-gradient(150deg, #fff7ed 0%, #ffffff 70%)",
        }}
      >
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
          <span className="muted" style={{ color: "#9a3412", fontWeight: 600 }}>
            Active Goals ({visibleGoals.length})
          </span>
          <Target size={16} color="#ea580c" />
        </div>
        <div className={`metric-lg tabular ${privacyMode ? "privacy-blur" : ""}`} style={{ color: "#c2410c" }}>
          {visibleGoals.length > 0 ? formatINR(totalGoalSaved) : "Hidden"}
        </div>
        <div className={`muted ${privacyMode ? "privacy-blur" : ""}`} style={{ marginTop: 4, color: "#7c2d12" }}>
          {visibleGoals.length > 0
            ? `${combinedPct}% of ${formatINR(totalGoalTarget)} combined target`
            : "Private goals hidden"}
        </div>
      </div>
    </section>
  );
}
