import { useState } from "react";
import {
  AlertTriangle,
  Bell,
  Bot,
  Brain,
  Eye,
  EyeOff,
  History,
  Home,
  Layers,
  Lock,
  LogOut,
  Mic,
  Monitor,
  Pencil,
  Plus,
  PlusCircle,
  RotateCcw,
  Sparkles,
  Target,
  Wallet,
  XCircle,
} from "lucide-react";
import type {
  AgentStatus,
  Bucket,
  DashboardAnalytics,
  DashboardSummary,
  LedgerEntry,
  ReminderStatus,
} from "../types/finance";
import { formatINR, formatShortDate, formatSignedINR, kindMeta } from "../utils/format";
import { IncomeAndTransferPanel } from "./ActionDrawers";
import { AgentChatPanel } from "./AgentChatPanel";
import { CashWalletSection } from "./CashWalletSection";
import { DailySpendChart } from "./DailySpendChart";
import { InsightsPanel } from "./InsightsPanel";

type MobileTab = "home" | "agent" | "insights" | "buckets" | "allocate" | "history";

interface MobileAppProps {
  summary: DashboardSummary;
  analytics: DashboardAnalytics | null;
  analyticsDays: number;
  agentStatus: AgentStatus | null;
  reminder: ReminderStatus | null;
  ledgerEntries: LedgerEntry[];
  showHidden: boolean;
  privacyMode: boolean;
  onRefresh: () => Promise<void>;
  onOpenReminder: () => void;
  onDismissReminder: () => Promise<void>;
  onChangeDays: (days: number) => void;
  onToggleShowHidden: () => void;
  onTogglePrivacy: () => void;
  onQuickSpend: (bucketId?: string) => void;
  onOpenNewBucket: (kind?: "flexible" | "goal") => void;
  onEditBucket: (bucket: Bucket) => void;
  onToggleHideBucket: (bucket: Bucket) => Promise<void>;
  onResolveFallback: (
    pendingId: string,
    bucketId: string,
    shortfall: number
  ) => Promise<void>;
  onCancelOverflow: (pendingId: string) => Promise<void>;
  onRevertExpense: (expenseId: string) => Promise<void>;
  onReceiveCash: (payload: {
    source: string;
    amount_rupees: number;
    purpose?: string;
  }) => Promise<void>;
  onSpendFromCash: (lotId: string) => void;
  onAllocateIncome: (payload: {
    source: string;
    total_rupees: number;
    allocations: { bucket_id: string; amount_rupees: number }[];
  }) => Promise<void>;
  onTransfer: (payload: {
    from_bucket_id: string;
    to_bucket_id: string;
    amount_rupees: number;
    note: string;
  }) => Promise<void>;
  onSwitchToPC: () => void;
  onLogout: () => void;
  onOpenResetData: () => void;
}

export function MobileApp({
  summary,
  analytics,
  analyticsDays,
  agentStatus,
  reminder,
  ledgerEntries,
  showHidden,
  privacyMode,
  onRefresh,
  onOpenReminder,
  onDismissReminder,
  onChangeDays,
  onToggleShowHidden,
  onTogglePrivacy,
  onQuickSpend,
  onOpenNewBucket,
  onEditBucket,
  onToggleHideBucket,
  onResolveFallback,
  onCancelOverflow,
  onRevertExpense,
  onReceiveCash,
  onSpendFromCash,
  onAllocateIncome,
  onTransfer,
  onSwitchToPC,
  onLogout,
  onOpenResetData,
}: MobileAppProps) {
  const [tab, setTab] = useState<MobileTab>("home");
  const [historyMode, setHistoryMode] = useState<"expenses" | "ledger">("expenses");
  const [search, setSearch] = useState("");
  const [voiceSignal, setVoiceSignal] = useState(0);

  const visibleBuckets = showHidden
    ? summary.buckets
    : summary.buckets.filter((b) => !b.is_hidden);
  const visibleGoals = visibleBuckets.filter(
    (b) => b.kind === "goal" || b.goal_target_rupees !== null
  );
  const hiddenCount = summary.buckets.filter((b) => b.is_hidden).length;

  const spentPct =
    summary.total_allocated_rupees > 0
      ? Math.round((summary.total_spent_rupees / summary.total_allocated_rupees) * 100)
      : 0;

  const q = search.trim().toLowerCase();
  const filteredExpenses = summary.recent_expenses.filter(
    (e) =>
      !q ||
      e.description.toLowerCase().includes(q) ||
      e.primary_bucket_name.toLowerCase().includes(q)
  );
  const filteredLedger = ledgerEntries.filter(
    (l) =>
      !q ||
      l.bucket_name.toLowerCase().includes(q) ||
      l.note.toLowerCase().includes(q)
  );

  return (
    <div className="mobile-frame">
      <header className="mobile-header">
        <div style={{ display: "flex", alignItems: "center", gap: 8, minWidth: 0, flexShrink: 0 }}>
          <div className="brand-mark" style={{ width: 28, height: 28, borderRadius: 8, flexShrink: 0 }}>
            <Sparkles size={14} />
          </div>
          <div style={{ whiteSpace: "nowrap" }}>
            <div style={{ fontWeight: 700, fontSize: 14.5, lineHeight: 1.15 }}>FinAgent</div>
            <div style={{ fontSize: 10.5, color: "var(--accent-text)", fontWeight: 600 }}>
              Mobile Wallet
            </div>
          </div>
        </div>

        <div style={{ display: "flex", gap: 5, alignItems: "center", flexShrink: 0 }}>
          <button
            className={`btn ${tab === "insights" ? "btn-primary" : "btn-secondary"}`}
            style={{ padding: "6px 8px", fontSize: 12 }}
            onClick={() => setTab(tab === "insights" ? "home" : "insights")}
            title="Coach & Pattern Insights"
          >
            <Brain size={14} />
          </button>
          <button
            className={`btn ${tab === "agent" ? "btn-primary" : "btn-emerald"}`}
            style={{ padding: "6px 9px", fontSize: 12 }}
            onClick={() => setTab(tab === "agent" ? "home" : "agent")}
            title="J.A.R.V.I.S AI Chat"
          >
            <Bot size={14} /> AI
          </button>
          <button
            className="btn btn-secondary"
            style={{ padding: "6px 8px", fontSize: 12 }}
            onClick={onOpenReminder}
            title="Daily Reminder"
          >
            <Bell size={14} color={reminder?.due_now ? "#f97316" : undefined} />
          </button>
          <button
            className="btn btn-secondary"
            style={{ padding: "6px 8px", fontSize: 12 }}
            onClick={onTogglePrivacy}
            title="Blur rupee amounts for privacy"
          >
            {privacyMode ? <EyeOff size={14} /> : <Eye size={14} />}
          </button>
          <button
            className="btn btn-secondary"
            style={{ padding: "6px 8px", fontSize: 12 }}
            onClick={onSwitchToPC}
            title="Switch to PC View"
          >
            <Monitor size={14} />
          </button>
          <button
            className="btn btn-secondary"
            style={{ padding: "6px 8px", fontSize: 12 }}
            onClick={onLogout}
            title="Sign Out"
          >
            <LogOut size={14} />
          </button>
        </div>
      </header>

      <main className="mobile-content">
        {reminder?.due_now && (
          <div className="alert alert-info" style={{ marginBottom: 0, padding: 12, fontSize: 13 }}>
            <div style={{ fontWeight: 700, marginBottom: 4 }}>Daily Check-In ({reminder.reminder_time_hhmm})</div>
            <div>{reminder.message}</div>
            <div style={{ display: "flex", gap: 8, marginTop: 8 }}>
              <button
                type="button"
                className="btn btn-primary"
                style={{ padding: "5px 10px", fontSize: 12 }}
                onClick={() => {
                  setTab("agent");
                  setVoiceSignal((s) => s + 1);
                }}
              >
                Speak Now
              </button>
              <button
                type="button"
                className="btn btn-secondary"
                style={{ padding: "5px 10px", fontSize: 12 }}
                onClick={() => void onDismissReminder()}
              >
                Zero-Spend Day
              </button>
            </div>
          </div>
        )}

        {summary.pending_overflows.map((po) => (
          <div
            key={po.pending_overflow_id}
            className="alert alert-warn"
            style={{ marginBottom: 0, padding: 14 }}
          >
            <div style={{ display: "flex", alignItems: "center", gap: 6, fontWeight: 700, fontSize: 14 }}>
              <AlertTriangle size={16} /> Shortfall {formatINR(po.shortfall_rupees)}
            </div>
            <p style={{ margin: "6px 0 10px", fontSize: 13 }}>
              <strong>{po.description}</strong> ({formatINR(po.amount_rupees)}) exceeds{" "}
              <strong>{po.primary_bucket_name}</strong>. Tap a bucket to cover{" "}
              {formatINR(po.shortfall_rupees)}:
            </p>
            <div style={{ display: "flex", flexDirection: "column", gap: 7 }}>
              {po.suggested_fallbacks
                .filter((f) => f.can_cover_full)
                .map((fb, idx) => (
                  <button
                    key={fb.bucket_id}
                    className={
                      idx === 0 && !fb.is_protected ? "btn btn-primary" : "btn btn-secondary"
                    }
                    style={{ justifyContent: "space-between", width: "100%" }}
                    onClick={() =>
                      void onResolveFallback(
                        po.pending_overflow_id,
                        fb.bucket_id,
                        po.shortfall_rupees
                      )
                    }
                  >
                    <span style={{ display: "inline-flex", alignItems: "center", gap: 5 }}>
                      {fb.is_protected && <Lock size={12} />}
                      {fb.bucket_name}
                    </span>
                    <span className="tabular">{formatINR(fb.available_rupees)} left</span>
                  </button>
                ))}
              <button
                className="btn btn-danger"
                style={{ width: "100%" }}
                onClick={() => void onCancelOverflow(po.pending_overflow_id)}
              >
                <XCircle size={14} /> Cancel Expense
              </button>
            </div>
          </div>
        ))}

        {tab === "home" && (
          <>
            <section className="mobile-hero animate-in">
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                <span style={{ color: "#d4d4d8", fontSize: 13 }}>
                  Available Liquidity
                </span>
                <span
                  className="pill tabular"
                  style={{ background: "rgba(249, 115, 22, 0.22)", color: "#fdba74" }}
                >
                  {100 - spentPct}% left
                </span>
              </div>
              <div
                className={`tabular ${privacyMode ? "privacy-blur" : ""}`}
                style={{
                  fontSize: 32,
                  fontWeight: 800,
                  letterSpacing: "-0.02em",
                  margin: "4px 0 12px",
                  color: "#ffffff",
                }}
              >
                {formatINR(summary.total_balance_rupees)}
              </div>

              <div
                style={{
                  display: "grid",
                  gridTemplateColumns: "1fr 1fr 1fr auto",
                  gap: 8,
                  alignItems: "center",
                  paddingTop: 10,
                  borderTop: "1px solid rgba(255, 255, 255, 0.12)",
                  fontSize: 12,
                }}
              >
                <div>
                  <div style={{ color: "#a1a1aa" }}>Allocated</div>
                  <strong className={`tabular ${privacyMode ? "privacy-blur" : ""}`} style={{ color: "#f4f4f5" }}>
                    {formatINR(summary.total_allocated_rupees)}
                  </strong>
                </div>
                <div>
                  <div style={{ color: "#a1a1aa" }}>Cash</div>
                  <strong className={`tabular ${privacyMode ? "privacy-blur" : ""}`} style={{ color: "#6ee7b7" }}>
                    {formatINR(summary.total_cash_rupees)}
                  </strong>
                </div>
                <div>
                  <div style={{ color: "#a1a1aa" }}>Spent</div>
                  <strong className={`tabular ${privacyMode ? "privacy-blur" : ""}`} style={{ color: "#fb923c" }}>
                    {formatINR(summary.total_spent_rupees)}
                  </strong>
                </div>
                <button
                  type="button"
                  className="btn btn-primary"
                  style={{ padding: "8px 12px", fontSize: 12 }}
                  onClick={() => {
                    setTab("agent");
                    setVoiceSignal((s) => s + 1);
                  }}
                >
                  <Mic size={14} /> Voice
                </button>
              </div>
            </section>

            <DailySpendChart
              analytics={analytics}
              days={analyticsDays}
              onChangeDays={onChangeDays}
              privacyMode={privacyMode}
              compact
            />

            {visibleGoals.length > 0 && (
              <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                  <strong style={{ fontSize: 14 }}>Your Goals ({visibleGoals.length})</strong>
                  <button
                    className="btn btn-secondary"
                    style={{ padding: "4px 9px", fontSize: 11 }}
                    onClick={() => onOpenNewBucket("goal")}
                  >
                    + Goal
                  </button>
                </div>
                {visibleGoals.map((goal) => (
                  <section
                    key={goal.id}
                    className="card animate-in"
                    style={{
                      padding: 14,
                      borderColor: "#fed7aa",
                      background: "#fff7ed",
                    }}
                  >
                    <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                      <span style={{ fontWeight: 700, fontSize: 14, color: "#9a3412" }}>
                        {privacyMode ? "Private Goal" : goal.name}
                      </span>
                      <div style={{ display: "flex", gap: 6, alignItems: "center" }}>
                        <strong className="tabular" style={{ color: "#c2410c", fontSize: 13 }}>
                          {goal.goal_progress_pct ?? 0}%
                        </strong>
                        <button
                          className="icon-btn"
                          onClick={() => void onToggleHideBucket(goal)}
                          title="Hide goal"
                        >
                          <EyeOff size={12} />
                        </button>
                      </div>
                    </div>
                    <div className="progress-track" style={{ margin: "8px 0", background: "#ffedd5" }}>
                      <div
                        className="progress-fill"
                        style={{
                          width: `${goal.goal_progress_pct ?? 0}%`,
                          background: "#f97316",
                        }}
                      />
                    </div>
                    <div className={`tabular ${privacyMode ? "privacy-blur" : ""}`} style={{ fontSize: 12, color: "#7c2d12" }}>
                      {formatINR(goal.balance_rupees)} saved of{" "}
                      {formatINR(goal.goal_target_rupees ?? 0)}
                    </div>
                  </section>
                ))}
              </div>
            )}

            <div>
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 8 }}>
                <strong style={{ fontSize: 14 }}>Quick Tap to Spend</strong>
                <button
                  className="btn btn-secondary"
                  style={{ padding: "4px 9px", fontSize: 11 }}
                  onClick={() => setTab("buckets")}
                >
                  All Buckets
                </button>
              </div>
              <div className="mobile-chip-row">
                {visibleBuckets.map((b) => (
                  <button
                    key={b.id}
                    className="mobile-chip"
                    onClick={() => onQuickSpend(b.id)}
                  >
                    <span>{privacyMode && b.kind === "goal" ? "Goal" : b.name}</span>
                    <span className={`tabular ${privacyMode ? "privacy-blur" : ""}`} style={{ color: "var(--accent-text)" }}>
                      {formatINR(b.balance_rupees)}
                    </span>
                  </button>
                ))}
              </div>
            </div>

            <div>
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 8 }}>
                <strong style={{ fontSize: 14 }}>Recent Activity</strong>
                <button
                  className="btn btn-secondary"
                  style={{ padding: "4px 9px", fontSize: 11 }}
                  onClick={() => setTab("history")}
                >
                  See All
                </button>
              </div>
              {summary.recent_expenses.length === 0 ? (
                <div className="card muted" style={{ padding: 14 }}>
                  No expenses logged yet. Tap the orange <strong>+</strong> button below to add one!
                </div>
              ) : (
                <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
                  {summary.recent_expenses.slice(0, 4).map((exp) => (
                    <div key={exp.id} className="mobile-tx-card">
                      <div style={{ minWidth: 0 }}>
                        <div style={{ fontWeight: 600, fontSize: 14, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                          {exp.description}
                        </div>
                        <div className="muted" style={{ fontSize: 12 }}>
                          {exp.primary_bucket_name}
                          {exp.payment_mode === "cash"
                            ? ` · Cash${exp.cash_source_label ? ` (${exp.cash_source_label})` : ""}`
                            : ""}{" "}
                          · {formatShortDate(exp.created_at)}
                        </div>
                      </div>
                      <strong className={`tabular ${privacyMode ? "privacy-blur" : ""}`} style={{ fontSize: 14 }}>
                        {formatINR(exp.amount_rupees)}
                      </strong>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </>
        )}

        {tab === "agent" && (
          <AgentChatPanel
            agentStatus={agentStatus}
            onLedgerChanged={onRefresh}
            onRevertExpense={onRevertExpense}
            compact
            autoStartVoiceSignal={voiceSignal}
          />
        )}

        {tab === "insights" && (
          <InsightsPanel
            privacyMode={privacyMode}
            onAskCoach={() => setTab("agent")}
          />
        )}

        {tab === "buckets" && (
          <>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 8 }}>
              <h2 style={{ margin: 0, fontSize: 18 }}>Buckets &amp; Goals</h2>
              <div style={{ display: "flex", gap: 6 }}>
                {hiddenCount > 0 && (
                  <button
                    className="btn btn-secondary"
                    style={{ padding: "6px 9px", fontSize: 12 }}
                    onClick={onToggleShowHidden}
                  >
                    {showHidden ? <EyeOff size={13} /> : <Eye size={13} />} ({hiddenCount})
                  </button>
                )}
                <button
                  className="btn btn-emerald"
                  style={{ padding: "6px 10px", fontSize: 12 }}
                  onClick={() => onOpenNewBucket("goal")}
                >
                  <PlusCircle size={14} /> Goal
                </button>
              </div>
            </div>
            <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
              {visibleBuckets.map((b) => {
                const meta = kindMeta[b.kind];
                const barColor =
                  b.warning_level === "EMPTY"
                    ? "#e11d48"
                    : b.warning_level === "LOW"
                    ? "#f59e0b"
                    : meta.color;
                return (
                  <div key={b.id} className="card animate-in" style={{ padding: 15 }}>
                    <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                      <div>
                        <strong style={{ fontSize: 15 }}>
                          {privacyMode && b.kind === "goal" ? "Private Goal" : b.name}
                        </strong>
                        <div style={{ display: "flex", gap: 6, marginTop: 4, flexWrap: "wrap" }}>
                          <span
                            className="pill"
                            style={{ background: meta.tint, color: meta.color }}
                          >
                            {meta.label}
                          </span>
                          {b.is_protected && (
                            <span className="pill pill-protected">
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

                      <div style={{ display: "flex", gap: 6 }}>
                        <button
                          className="icon-btn"
                          onClick={() => onEditBucket(b)}
                          title="Edit"
                        >
                          <Pencil size={12} />
                        </button>
                        <button
                          className="icon-btn"
                          onClick={() => void onToggleHideBucket(b)}
                          title={b.is_hidden ? "Unhide" : "Hide"}
                        >
                          {b.is_hidden ? <Eye size={12} /> : <EyeOff size={12} />}
                        </button>
                        <button
                          className="btn btn-secondary"
                          style={{ padding: "5px 9px", fontSize: 12 }}
                          onClick={() => onQuickSpend(b.id)}
                        >
                          Spend
                        </button>
                      </div>
                    </div>

                    <div style={{ display: "flex", justifyContent: "space-between", marginTop: 12 }}>
                      <strong className={`tabular ${privacyMode ? "privacy-blur" : ""}`} style={{ fontSize: 20 }}>
                        {formatINR(b.balance_rupees)}
                      </strong>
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

                    {b.goal_target_rupees && (
                      <div
                        className={`tabular ${privacyMode ? "privacy-blur" : ""}`}
                        style={{
                          fontSize: 12,
                          color: "#be185d",
                          display: "flex",
                          alignItems: "center",
                          gap: 5,
                        }}
                      >
                        <Target size={12} /> Goal: {formatINR(b.goal_target_rupees)} (
                        {b.goal_progress_pct ?? 0}%)
                      </div>
                    )}
                  </div>
                );
              })}
            </div>

            <div style={{ marginTop: 12 }}>
              <CashWalletSection
                totalCashRupees={summary.total_cash_rupees}
                cashLots={summary.cash_lots}
                privacyMode={privacyMode}
                onReceiveCash={onReceiveCash}
                onSpendFromCash={onSpendFromCash}
              />
            </div>

            <button
              type="button"
              className="btn btn-danger"
              style={{ width: "100%", marginTop: 4, padding: "10px 12px" }}
              onClick={onOpenResetData}
            >
              <RotateCcw size={14} /> Reset All Account Data
            </button>
          </>
        )}

        {tab === "allocate" && (
          <IncomeAndTransferPanel
            buckets={summary.buckets}
            isMobile
            onAllocateIncome={onAllocateIncome}
            onTransfer={onTransfer}
          />
        )}

        {tab === "history" && (
          <>
            <div style={{ display: "flex", gap: 8 }}>
              <button
                className={`btn ${historyMode === "expenses" ? "btn-primary" : "btn-secondary"}`}
                style={{ flex: 1 }}
                onClick={() => setHistoryMode("expenses")}
              >
                Expenses ({summary.recent_expenses.length})
              </button>
              <button
                className={`btn ${historyMode === "ledger" ? "btn-primary" : "btn-secondary"}`}
                style={{ flex: 1 }}
                onClick={() => setHistoryMode("ledger")}
              >
                Audit Log ({ledgerEntries.length})
              </button>
            </div>

            <input
              className="input"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search bucket, item, note..."
            />

            {historyMode === "expenses" ? (
              <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
                {filteredExpenses.length === 0 ? (
                  <p className="muted">No matching expenses.</p>
                ) : (
                  filteredExpenses.map((e) => (
                    <div key={e.id} className="mobile-tx-card">
                      <div>
                        <div style={{ fontWeight: 600, fontSize: 14 }}>{e.description}</div>
                        <div className="muted" style={{ fontSize: 12 }}>
                          {e.primary_bucket_name}
                          {e.payment_mode === "cash"
                            ? ` · Cash${e.cash_source_label ? ` (${e.cash_source_label})` : ""}`
                            : ""}{" "}
                          · {e.status.replace("_", " ")}
                        </div>
                      </div>
                      <div style={{ textAlign: "right" }}>
                        <strong className={`tabular ${privacyMode ? "privacy-blur" : ""}`}>
                          {formatINR(e.amount_rupees)}
                        </strong>
                        <div className="muted" style={{ fontSize: 11 }}>
                          {formatShortDate(e.created_at)}
                        </div>
                        {e.status === "committed" && (
                          <button
                            type="button"
                            className="btn btn-secondary"
                            style={{ padding: "3px 7px", fontSize: 10.5, marginTop: 4 }}
                            onClick={() => void onRevertExpense(e.id)}
                          >
                            <RotateCcw size={10} /> Revert
                          </button>
                        )}
                      </div>
                    </div>
                  ))
                )}
              </div>
            ) : (
              <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
                {filteredLedger.length === 0 ? (
                  <p className="muted">No ledger entries yet.</p>
                ) : (
                  filteredLedger.map((entry) => (
                    <div key={entry.id} className="mobile-tx-card">
                      <div style={{ minWidth: 0 }}>
                        <div style={{ fontWeight: 600, fontSize: 13 }}>
                          {entry.bucket_name} ·{" "}
                          <span style={{ color: "var(--accent-text)" }}>
                            {entry.entry_type.replace("_", " ")}
                          </span>
                        </div>
                        <div className="muted" style={{ fontSize: 12 }}>
                          {entry.note}
                        </div>
                      </div>
                      <div style={{ textAlign: "right", flexShrink: 0 }}>
                        <strong
                          className={`tabular ${privacyMode ? "privacy-blur" : ""}`}
                          style={{
                            color: entry.delta_rupees >= 0 ? "var(--emerald)" : "var(--rose)",
                          }}
                        >
                          {formatSignedINR(entry.delta_rupees)}
                        </strong>
                        <div className={`muted tabular ${privacyMode ? "privacy-blur" : ""}`} style={{ fontSize: 11 }}>
                          Bal {formatINR(entry.balance_after_rupees)}
                        </div>
                      </div>
                    </div>
                  ))
                )}
              </div>
            )}
          </>
        )}
      </main>

      <nav className="mobile-bottom-nav" aria-label="Mobile Navigation">
        <button
          className={`mobile-nav-btn ${tab === "home" ? "active" : ""}`}
          onClick={() => setTab("home")}
        >
          <Home size={19} />
          <span>Home</span>
        </button>

        <button
          className={`mobile-nav-btn ${tab === "buckets" ? "active" : ""}`}
          onClick={() => setTab("buckets")}
        >
          <Layers size={19} />
          <span>Buckets</span>
        </button>

        <button
          className="mobile-fab"
          aria-label="Log Expense"
          onClick={() => onQuickSpend(undefined)}
        >
          <Plus size={24} />
        </button>

        <button
          className={`mobile-nav-btn ${tab === "allocate" ? "active" : ""}`}
          onClick={() => setTab("allocate")}
        >
          <Wallet size={19} />
          <span>Allocate</span>
        </button>

        <button
          className={`mobile-nav-btn ${tab === "history" ? "active" : ""}`}
          onClick={() => setTab("history")}
        >
          <History size={19} />
          <span>History</span>
        </button>
      </nav>
    </div>
  );
}
