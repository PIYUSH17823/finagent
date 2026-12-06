import { Eye, EyeOff, Pencil, PlusCircle, Target } from "lucide-react";
import type { Bucket } from "../types/finance";
import { formatINR } from "../utils/format";

interface GoalsSectionProps {
  buckets: Bucket[];
  showHidden: boolean;
  privacyMode: boolean;
  onToggleShowHidden: () => void;
  onAddGoal: () => void;
  onEditGoal: (bucket: Bucket) => void;
  onToggleHide: (bucket: Bucket) => Promise<void>;
}

export function GoalsSection({
  buckets,
  showHidden,
  privacyMode,
  onToggleShowHidden,
  onAddGoal,
  onEditGoal,
  onToggleHide,
}: GoalsSectionProps) {
  const allGoals = buckets.filter(
    (b) => b.kind === "goal" || b.goal_target_rupees !== null
  );
  const hiddenCount = allGoals.filter((g) => g.is_hidden).length;
  const visibleGoals = showHidden ? allGoals : allGoals.filter((g) => !g.is_hidden);

  return (
    <section style={{ marginBottom: 22 }} className="animate-in">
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
            <Target size={17} color="#f97316" /> Savings Goals ({visibleGoals.length})
          </h2>
          <div className="muted" style={{ fontSize: 12 }}>
            Add multiple goals, edit targets, or hide sensitive goals from your main screen
          </div>
        </div>

        <div style={{ display: "flex", gap: 8 }}>
          {hiddenCount > 0 && (
            <button
              className="btn btn-secondary"
              style={{ padding: "6px 11px", fontSize: 12 }}
              onClick={onToggleShowHidden}
            >
              {showHidden ? <EyeOff size={13} /> : <Eye size={13} />}
              {showHidden ? "Hide Private" : `Show Hidden (${hiddenCount})`}
            </button>
          )}
          <button
            className="btn btn-emerald"
            style={{ padding: "6px 11px", fontSize: 12 }}
            onClick={onAddGoal}
          >
            <PlusCircle size={13} /> Add Goal
          </button>
        </div>
      </div>

      {visibleGoals.length === 0 ? (
        <div className="card muted" style={{ fontSize: 13 }}>
          {hiddenCount > 0
            ? `${hiddenCount} goal(s) are currently hidden for privacy. Click "Show Hidden (${hiddenCount})" to view them.`
            : "No goals set yet. Click Add Goal to create a target!"}
        </div>
      ) : (
        <div className="bucket-grid">
          {visibleGoals.map((goal) => {
            const target = goal.goal_target_rupees ?? 0;
            const remaining = Math.max(0, target - goal.balance_rupees);
            let paceText = "No deadline";
            if (goal.goal_deadline && remaining > 0) {
              const msLeft = new Date(goal.goal_deadline).getTime() - Date.now();
              const monthsLeft = Math.max(
                1,
                Math.ceil(msLeft / (1000 * 60 * 60 * 24 * 30))
              );
              paceText = `${formatINR(Math.ceil(remaining / monthsLeft))}/mo · ${monthsLeft}m left`;
            } else if (target > 0 && remaining === 0) {
              paceText = "Target reached!";
            }

            return (
              <div
                key={goal.id}
                className="card card-interactive"
                style={{
                  borderColor: goal.is_hidden ? "#d8b4fe" : "#fed7aa",
                  background: goal.is_hidden
                    ? "linear-gradient(150deg, #faf5ff, #ffffff)"
                    : "linear-gradient(150deg, #fff7ed, #ffffff)",
                }}
              >
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 8 }}>
                  <strong style={{ fontSize: 15 }}>
                    {privacyMode ? "Private Goal" : goal.name}
                  </strong>
                  <div style={{ display: "flex", gap: 6 }}>
                    <button
                      className="icon-btn"
                      onClick={() => onEditGoal(goal)}
                      title="Edit goal target or deadline"
                    >
                      <Pencil size={13} />
                    </button>
                    <button
                      className="icon-btn"
                      onClick={() => void onToggleHide(goal)}
                      title={goal.is_hidden ? "Unhide goal" : "Hide goal from default view"}
                    >
                      {goal.is_hidden ? <Eye size={13} /> : <EyeOff size={13} />}
                    </button>
                  </div>
                </div>

                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "baseline", marginTop: 12 }}>
                  <span
                    className={`tabular ${privacyMode ? "privacy-blur" : ""}`}
                    style={{ fontSize: 22, fontWeight: 800, color: "#c2410c" }}
                  >
                    {formatINR(goal.balance_rupees)}
                  </span>
                  <span className="tabular muted" style={{ fontWeight: 700 }}>
                    {goal.goal_progress_pct ?? 0}%
                  </span>
                </div>

                <div className="progress-track" style={{ background: "#ffedd5" }}>
                  <div
                    className="progress-fill"
                    style={{
                      width: `${goal.goal_progress_pct ?? 0}%`,
                      background: "linear-gradient(90deg, #f97316, #fb923c)",
                    }}
                  />
                </div>

                <div style={{ display: "flex", justifyContent: "space-between", fontSize: 12, color: "#7c2d12", marginTop: 6 }}>
                  <span className={privacyMode ? "privacy-blur" : ""}>
                    Target {formatINR(target)}
                  </span>
                  <span className={`tabular ${privacyMode ? "privacy-blur" : ""}`}>
                    {paceText}
                  </span>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </section>
  );
}
