import { useEffect, useState } from "react";
import { ArrowDownRight, Bell, Bot, Eye, EyeOff, Smartphone, Wallet } from "lucide-react";
import { api, clearStoredToken, getStoredToken } from "./api/client";
import {
  EditBucketDrawer,
  ExpenseDrawer,
  IncomeAndTransferPanel,
  NewBucketDrawer,
} from "./components/ActionDrawers";
import { AgentChatPanel } from "./components/AgentChatPanel";
import { AllocationChart } from "./components/AllocationChart";
import { AuthScreen } from "./components/AuthScreen";
import { BucketGrid } from "./components/BucketGrid";
import { CashWalletSection } from "./components/CashWalletSection";
import { DailySpendChart } from "./components/DailySpendChart";
import { FinAgentLoader } from "./components/FinAgentLoader";
import { GoalsSection } from "./components/GoalsSection";
import { InsightsPanel } from "./components/InsightsPanel";
import { JarvisVoiceHud } from "./components/JarvisVoiceHud";
import { KpiRow } from "./components/KpiRow";
import { MobileApp } from "./components/MobileApp";
import { OverflowBanner } from "./components/OverflowBanner";
import { ReminderModal } from "./components/ReminderModal";
import { ResetDataModal } from "./components/ResetDataModal";
import { Sidebar, type NavTab } from "./components/Sidebar";
import { Toast, type ToastMessage } from "./components/Toast";
import { TransactionsTable } from "./components/TransactionsTable";
import { useViewportMode } from "./hooks/useViewportMode";
import type {
  AgentStatus,
  AuthUser,
  Bucket,
  BucketKind,
  DashboardAnalytics,
  DashboardSummary,
  LedgerEntry,
  ReminderStatus,
} from "./types/finance";

export default function App() {
  const { activeMode, setOverride } = useViewportMode();
  const [authUser, setAuthUser] = useState<AuthUser | null>(null);
  const [authChecking, setAuthChecking] = useState(true);
  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [analytics, setAnalytics] = useState<DashboardAnalytics | null>(null);
  const [agentStatus, setAgentStatus] = useState<AgentStatus | null>(null);
  const [reminder, setReminder] = useState<ReminderStatus | null>(null);
  const [reminderOpen, setReminderOpen] = useState(false);
  const [resetModalOpen, setResetModalOpen] = useState(false);
  const [analyticsDays, setAnalyticsDays] = useState(14);
  const [ledgerEntries, setLedgerEntries] = useState<LedgerEntry[]>([]);
  const [loading, setLoading] = useState(true);
  const [activeTab, setActiveTab] = useState<NavTab>("overview");
  const [showHidden, setShowHidden] = useState(false);
  const [privacyMode, setPrivacyMode] = useState(false);

  const [toast, setToast] = useState<ToastMessage | null>(null);

  const notify = (type: ToastMessage["type"], text: string) =>
    setToast({ id: Date.now(), type, text });

  const [expenseDrawerOpen, setExpenseDrawerOpen] = useState(false);
  const [quickSpendBucketId, setQuickSpendBucketId] = useState<string | undefined>();
  const [quickSpendMode, setQuickSpendMode] = useState<"bucket" | "cash">("bucket");
  const [quickSpendCashLotId, setQuickSpendCashLotId] = useState<string | undefined>();
  const [newBucketOpen, setNewBucketOpen] = useState(false);
  const [newBucketKind, setNewBucketKind] = useState<BucketKind>("flexible");
  const [editingBucket, setEditingBucket] = useState<Bucket | null>(null);

  async function refreshAll(days = analyticsDays) {
    try {
      const [sum, ledger, stats, agStatus, remStatus] = await Promise.all([
        api.getSummary(),
        api.getLedger(60),
        api.getAnalytics(days),
        api.getAgentStatus(),
        api.getReminderStatus(),
      ]);
      setSummary(sum);
      setLedgerEntries(ledger);
      setAnalytics(stats);
      setAgentStatus(agStatus);
      setReminder(remStatus);
    } catch (err) {
      notify(
        "error",
        err instanceof Error ? err.message : "Failed to load FinAgent data."
      );
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    function onUnauthorized() {
      setAuthUser(null);
      setSummary(null);
      setLoading(false);
    }
    window.addEventListener("finagent:unauthorized", onUnauthorized);

    async function bootstrap() {
      const token = getStoredToken();
      if (!token) {
        setAuthChecking(false);
        setLoading(false);
        return;
      }
      try {
        const me = await api.getMe();
        setAuthUser(me);
        await refreshAll(analyticsDays);
      } catch {
        clearStoredToken();
        setAuthUser(null);
        setLoading(false);
      } finally {
        setAuthChecking(false);
      }
    }
    void bootstrap();
    return () => window.removeEventListener("finagent:unauthorized", onUnauthorized);
  }, []);

  function handleLogout() {
    clearStoredToken();
    setAuthUser(null);
    setSummary(null);
    setAnalytics(null);
    setLedgerEntries([]);
    setReminder(null);
  }

  async function handleResetData() {
    try {
      const res = await api.resetMyData();
      notify("info", res.message);
      await refreshAll();
    } catch (err) {
      notify("error", err instanceof Error ? err.message : "Could not reset account data.");
    }
  }

  async function handleChangeAnalyticsDays(nextDays: number) {
    setAnalyticsDays(nextDays);
    try {
      const stats = await api.getAnalytics(nextDays);
      setAnalytics(stats);
    } catch {
      // ignore transient error
    }
  }

  async function handleRecordExpense(payload: {
    description: string;
    amount_rupees: number;
    bucket_id: string;
    merchant?: string;
    payment_mode?: "bucket" | "cash";
    cash_lot_id?: string | null;
  }) {
    try {
      const res = await api.recordExpense(payload);
      notify(
        res.status === "NEEDS_FALLBACK" || res.warnings.length > 0 ? "warn" : "info",
        res.message
      );
      await refreshAll();
    } catch (err) {
      notify("error", err instanceof Error ? err.message : "Could not record expense.");
    }
  }

  async function handleResolveFallback(
    pendingId: string,
    bucketId: string,
    shortfall: number
  ) {
    try {
      const res = await api.resolveOverflow(pendingId, {
        action: "deduct_split",
        fallback_allocations: [{ bucket_id: bucketId, amount_rupees: shortfall }],
      });
      notify("info", res.message);
      await refreshAll();
    } catch (err) {
      notify("error", err instanceof Error ? err.message : "Failed to resolve overflow.");
    }
  }

  async function handleCancelOverflow(pendingId: string) {
    try {
      const res = await api.resolveOverflow(pendingId, {
        action: "cancel",
        fallback_allocations: [],
      });
      notify("info", res.message);
      await refreshAll();
    } catch (err) {
      notify("error", err instanceof Error ? err.message : "Failed to cancel overflow.");
    }
  }

  async function handleAllocateIncome(payload: {
    source: string;
    total_rupees: number;
    allocations: { bucket_id: string; amount_rupees: number }[];
  }) {
    try {
      const res = await api.allocateIncome(payload);
      notify("info", res.message);
      await refreshAll();
    } catch (err) {
      notify("error", err instanceof Error ? err.message : "Allocation failed.");
    }
  }

  async function handleTransfer(payload: {
    from_bucket_id: string;
    to_bucket_id: string;
    amount_rupees: number;
    note: string;
  }) {
    try {
      await api.transferBetweenBuckets(payload);
      notify("info", "Transferred funds between buckets.");
      await refreshAll();
    } catch (err) {
      notify("error", err instanceof Error ? err.message : "Transfer failed.");
    }
  }

  async function handleToggleHideBucket(bucket: Bucket) {
    try {
      await api.updateBucket(bucket.id, { is_hidden: !bucket.is_hidden });
      notify(
        "info",
        !bucket.is_hidden
          ? "Hidden from default view."
          : "Restored to default view."
      );
      await refreshAll();
    } catch (err) {
      notify("error", err instanceof Error ? err.message : "Could not update visibility.");
    }
  }

  async function handleRevertExpense(expenseId: string) {
    try {
      const res = await api.revertExpense(expenseId);
      notify("info", res.message);
      await refreshAll();
    } catch (err) {
      notify("error", err instanceof Error ? err.message : "Could not revert expense.");
    }
  }

  async function handleReceiveCash(payload: {
    source: string;
    amount_rupees: number;
    purpose?: string;
  }) {
    try {
      const lot = await api.receiveCash(payload);
      notify("info", `Tracked ₹${lot.initial_rupees.toLocaleString("en-IN")} cash from ${lot.source}.`);
      await refreshAll();
    } catch (err) {
      notify("error", err instanceof Error ? err.message : "Failed to record cash.");
    }
  }

  async function handleSaveReminder(payload: {
    enabled: boolean;
    reminder_time_hhmm: string;
  }) {
    try {
      const updated = await api.updateReminderPreferences({
        ...payload,
        timezone_name: Intl.DateTimeFormat().resolvedOptions().timeZone || "Asia/Kolkata",
      });
      setReminder(updated);
      notify(
        "info",
        updated.enabled
          ? `Daily check-in set for ${updated.reminder_time_hhmm}.`
          : "Daily reminder paused."
      );
    } catch (err) {
      notify(
        "error",
        err instanceof Error ? err.message : "Could not save reminder settings."
      );
    }
  }

  async function handleDismissReminder() {
    try {
      const updated = await api.dismissReminder();
      setReminder(updated);
      notify("info", "Marked today as checked in. Zero-spend day recorded.");
    } catch (err) {
      notify(
        "error",
        err instanceof Error ? err.message : "Could not dismiss reminder."
      );
    }
  }

  function openExpenseFor(bucketId?: string) {
    setQuickSpendMode("bucket");
    setQuickSpendCashLotId(undefined);
    setQuickSpendBucketId(bucketId);
    setExpenseDrawerOpen(true);
  }

  function openCashSpendFor(lotId: string) {
    setQuickSpendMode("cash");
    setQuickSpendCashLotId(lotId);
    setQuickSpendBucketId(undefined);
    setExpenseDrawerOpen(true);
  }

  function openNewBucket(kind: BucketKind = "flexible") {
    setNewBucketKind(kind);
    setNewBucketOpen(true);
  }

  if (authChecking) {
    return <FinAgentLoader subtitle="Verifying your private session..." />;
  }

  if (!authUser) {
    return (
      <AuthScreen
        onAuthenticated={(user) => {
          setAuthUser(user);
          setLoading(true);
          void refreshAll(analyticsDays);
        }}
      />
    );
  }

  if (loading || !summary) {
    return <FinAgentLoader subtitle="Syncing buckets, Cash Lots & J.A.R.V.I.S..." />;
  }

  const pageTitles: Record<NavTab, { title: string; sub: string }> = {
    overview: {
      title: "Financial Command Center",
      sub: "Daily spend velocity, multi-goal tracking, and overflow guardrails",
    },
    agent: {
      title: "J.A.R.V.I.S Voice & Chat",
      sub: "Natural-language expense logging with live Gemini/Mock tool traces",
    },
    insights: {
      title: "CoachAgent & Pattern Memory",
      sub: "Weekend spikes, recurring leaks, runway risk & semantic recall",
    },
    buckets: {
      title: "Buckets & Goals",
      sub: "Add unlimited goals, edit targets, or hide private goals anytime",
    },
    rebalance: {
      title: "Income Allocation & Rebalancing",
      sub: "Split salary across buckets or move funds with full audit entries",
    },
    ledger: {
      title: "Transactions & Immutable Audit Log",
      sub: "Every rupee allocated, deducted, or split across fallback buckets",
    },
  };

  const isMobile = activeMode === "phone";
  const hiddenCount = summary.buckets.filter((b) => b.is_hidden).length;

  return (
    <>
      {isMobile ? (
        <MobileApp
          summary={summary}
          analytics={analytics}
          analyticsDays={analyticsDays}
          agentStatus={agentStatus}
          reminder={reminder}
          ledgerEntries={ledgerEntries}
          showHidden={showHidden}
          privacyMode={privacyMode}
          onRefresh={() => refreshAll()}
          onChangeDays={handleChangeAnalyticsDays}
          onToggleShowHidden={() => setShowHidden((v) => !v)}
          onTogglePrivacy={() => setPrivacyMode((v) => !v)}
          onQuickSpend={openExpenseFor}
          onOpenNewBucket={(k) => openNewBucket(k ?? "flexible")}
          onEditBucket={setEditingBucket}
          onToggleHideBucket={handleToggleHideBucket}
          onResolveFallback={handleResolveFallback}
          onCancelOverflow={handleCancelOverflow}
          onRevertExpense={handleRevertExpense}
          onReceiveCash={handleReceiveCash}
          onSpendFromCash={openCashSpendFor}
          onAllocateIncome={handleAllocateIncome}
          onTransfer={handleTransfer}
          onOpenReminder={() => setReminderOpen(true)}
          onDismissReminder={handleDismissReminder}
          onSwitchToPC={() => setOverride("pc")}
          onLogout={handleLogout}
          onOpenResetData={() => setResetModalOpen(true)}
        />
      ) : (
        <div className="app-shell">
          <Sidebar
            user={authUser}
            activeTab={activeTab}
            onSelectTab={setActiveTab}
            onOpenNewBucket={() => openNewBucket("flexible")}
            onSwitchToPhone={() => setOverride("phone")}
            onLogout={handleLogout}
            onOpenResetData={() => setResetModalOpen(true)}
            pendingCount={summary.pending_overflows.length}
          />

          <div className="main-area">
            <header className="topbar">
              <div>
                <h1 style={{ margin: 0, fontSize: 20 }}>{pageTitles[activeTab].title}</h1>
                <div className="muted">{pageTitles[activeTab].sub}</div>
              </div>

              <div style={{ display: "flex", alignItems: "center", gap: 9 }}>
                <span className="badge">
                  <span className="live-dot" /> Ledger Verified
                </span>
                <button
                  className="btn btn-secondary"
                  onClick={() => setPrivacyMode((v) => !v)}
                  title="Blur amounts & mask private goal names"
                >
                  {privacyMode ? <EyeOff size={14} /> : <Eye size={14} />}
                  {privacyMode ? "Private" : "Mask ₹"}
                </button>
                <button
                  className="btn btn-secondary"
                  onClick={() => setReminderOpen(true)}
                  title="Configure daily check-in reminder"
                  style={{ position: "relative" }}
                >
                  <Bell size={14} />
                  {reminder?.enabled ? reminder.reminder_time_hhmm : "Paused"}
                  {reminder?.due_now && (
                    <span
                      style={{
                        width: 7,
                        height: 7,
                        borderRadius: "50%",
                        background: "var(--accent)",
                        display: "inline-block",
                      }}
                    />
                  )}
                </button>
                <button
                  className="btn btn-secondary"
                  onClick={() => setOverride("phone")}
                  title="Preview dedicated Phone UI"
                >
                  <Smartphone size={14} /> Phone UI
                </button>
                <button
                  className="btn btn-emerald"
                  onClick={() => setActiveTab("agent")}
                >
                  <Bot size={15} /> Ask Agent
                </button>
                <button
                  className="btn btn-secondary"
                  onClick={() => setActiveTab("rebalance")}
                >
                  <Wallet size={15} /> Allocate
                </button>
                <button
                  className="btn btn-primary"
                  onClick={() => openExpenseFor(undefined)}
                >
                  <ArrowDownRight size={15} /> Log Expense
                </button>
              </div>
            </header>

            <main className="content">
              {reminder?.due_now && (
                <div
                  className="card"
                  style={{
                    marginBottom: 16,
                    padding: "12px 16px",
                    borderColor: "#fed7aa",
                    background: "#fff7ed",
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "space-between",
                    gap: 12,
                    flexWrap: "wrap",
                  }}
                >
                  <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
                    <Bell size={16} color="var(--accent)" />
                    <div>
                      <strong style={{ fontSize: 13.5 }}>Daily Check-In Due</strong>
                      <div className="muted" style={{ fontSize: 12.5 }}>
                        {reminder.message}
                      </div>
                    </div>
                  </div>
                  <div style={{ display: "flex", gap: 8 }}>
                    <button
                      className="btn btn-primary"
                      onClick={() => setActiveTab("agent")}
                    >
                      Ask JARVIS
                    </button>
                    <button
                      className="btn btn-secondary"
                      onClick={() => void handleDismissReminder()}
                    >
                      Zero-Spend Day
                    </button>
                  </div>
                </div>
              )}

              <OverflowBanner
                overflows={summary.pending_overflows}
                onResolve={handleResolveFallback}
                onCancel={handleCancelOverflow}
              />

              {activeTab === "overview" && (
                <>
                  <KpiRow summary={summary} privacyMode={privacyMode} />

                  <div className="overview-split">
                    <DailySpendChart
                      analytics={analytics}
                      days={analyticsDays}
                      onChangeDays={handleChangeAnalyticsDays}
                      privacyMode={privacyMode}
                    />
                    <AllocationChart buckets={summary.buckets.filter((b) => showHidden || !b.is_hidden)} />
                  </div>

                  <GoalsSection
                    buckets={summary.buckets}
                    showHidden={showHidden}
                    privacyMode={privacyMode}
                    onToggleShowHidden={() => setShowHidden((v) => !v)}
                    onAddGoal={() => openNewBucket("goal")}
                    onEditGoal={setEditingBucket}
                    onToggleHide={handleToggleHideBucket}
                  />

                  <CashWalletSection
                    totalCashRupees={summary.total_cash_rupees}
                    cashLots={summary.cash_lots}
                    privacyMode={privacyMode}
                    onReceiveCash={handleReceiveCash}
                    onSpendFromCash={openCashSpendFor}
                  />

                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 12 }}>
                    <h2 style={{ margin: 0, fontSize: 16 }}>All Buckets</h2>
                    <div style={{ display: "flex", gap: 8 }}>
                      {hiddenCount > 0 && (
                        <button
                          className="btn btn-secondary"
                          style={{ padding: "6px 10px", fontSize: 12 }}
                          onClick={() => setShowHidden((v) => !v)}
                        >
                          {showHidden ? "Hide Private" : `Show Hidden (${hiddenCount})`}
                        </button>
                      )}
                      <button
                        className="btn btn-secondary"
                        style={{ padding: "6px 10px", fontSize: 12 }}
                        onClick={() => setActiveTab("buckets")}
                      >
                        Expand
                      </button>
                    </div>
                  </div>
                  <BucketGrid
                    buckets={summary.buckets}
                    showHidden={showHidden}
                    privacyMode={privacyMode}
                    onQuickSpend={(id) => openExpenseFor(id)}
                    onEditBucket={setEditingBucket}
                    onToggleHide={handleToggleHideBucket}
                  />

                  <div style={{ marginTop: 22 }}>
                    <TransactionsTable
                      expenses={summary.recent_expenses}
                      ledgerEntries={ledgerEntries}
                      onRevertExpense={handleRevertExpense}
                    />
                  </div>
                </>
              )}

              {activeTab === "agent" && (
                <AgentChatPanel
                  agentStatus={agentStatus}
                  onLedgerChanged={() => refreshAll()}
                  onRevertExpense={handleRevertExpense}
                />
              )}

              {activeTab === "insights" && (
                <InsightsPanel
                  privacyMode={privacyMode}
                  onAskCoach={() => setActiveTab("agent")}
                />
              )}

              {activeTab === "buckets" && (
                <>
                  <GoalsSection
                    buckets={summary.buckets}
                    showHidden={showHidden}
                    privacyMode={privacyMode}
                    onToggleShowHidden={() => setShowHidden((v) => !v)}
                    onAddGoal={() => openNewBucket("goal")}
                    onEditGoal={setEditingBucket}
                    onToggleHide={handleToggleHideBucket}
                  />

                  <CashWalletSection
                    totalCashRupees={summary.total_cash_rupees}
                    cashLots={summary.cash_lots}
                    privacyMode={privacyMode}
                    onReceiveCash={handleReceiveCash}
                    onSpendFromCash={openCashSpendFor}
                  />
                  <BucketGrid
                    buckets={summary.buckets}
                    showHidden={showHidden}
                    privacyMode={privacyMode}
                    onQuickSpend={(id) => openExpenseFor(id)}
                    onEditBucket={setEditingBucket}
                    onToggleHide={handleToggleHideBucket}
                  />
                </>
              )}

              {activeTab === "rebalance" && (
                <IncomeAndTransferPanel
                  buckets={summary.buckets}
                  onAllocateIncome={handleAllocateIncome}
                  onTransfer={handleTransfer}
                />
              )}

              {activeTab === "ledger" && (
                <TransactionsTable
                  expenses={summary.recent_expenses}
                  ledgerEntries={ledgerEntries}
                  defaultView="ledger"
                  onRevertExpense={handleRevertExpense}
                />
              )}
            </main>
          </div>
        </div>
      )}

      <ExpenseDrawer
        open={expenseDrawerOpen}
        buckets={summary.buckets}
        cashLots={summary.cash_lots}
        initialBucketId={quickSpendBucketId}
        initialPaymentMode={quickSpendMode}
        initialCashLotId={quickSpendCashLotId}
        isMobile={isMobile}
        onClose={() => setExpenseDrawerOpen(false)}
        onSubmit={handleRecordExpense}
      />

      <NewBucketDrawer
        open={newBucketOpen}
        allBuckets={summary.buckets}
        defaultKind={newBucketKind}
        isMobile={isMobile}
        onClose={() => setNewBucketOpen(false)}
        onCreate={async (payload, adjustments) => {
          try {
            await Promise.all(
              adjustments.map((adj) =>
                api.updateBucket(adj.bucket_id, { default_split_pct: adj.new_split_pct })
              )
            );
            await api.createBucket(payload);
            notify(
              "info",
              payload.is_hidden
                ? "Private bucket created and hidden."
                : `Created '${payload.name}'${adjustments.length ? " & rebalanced splits to 100%" : ""}.`
            );
            await refreshAll();
          } catch (err) {
            notify("error", err instanceof Error ? err.message : "Could not create bucket.");
          }
        }}
      />

      <EditBucketDrawer
        bucket={editingBucket}
        allBuckets={summary.buckets}
        isMobile={isMobile}
        onClose={() => setEditingBucket(null)}
        onSave={async (id, payload, adjustments) => {
          try {
            await Promise.all(
              adjustments.map((adj) =>
                api.updateBucket(adj.bucket_id, { default_split_pct: adj.new_split_pct })
              )
            );
            await api.updateBucket(id, payload);
            notify(
              "info",
              payload.is_hidden
                ? "Saved and hidden from default view."
                : adjustments.length
                ? "Saved & rebalanced splits to 100%."
                : "Changes saved."
            );
            await refreshAll();
          } catch (err) {
            notify("error", err instanceof Error ? err.message : "Failed to update bucket.");
          }
        }}
        onDelete={async (id, transferToBucketId) => {
          try {
            const res = await api.deleteBucket(id, transferToBucketId);
            notify("info", res.message);
            await refreshAll();
          } catch (err) {
            notify("error", err instanceof Error ? err.message : "Failed to delete bucket.");
          }
        }}
      />

      <ReminderModal
        open={reminderOpen}
        reminder={reminder}
        isMobile={isMobile}
        onClose={() => setReminderOpen(false)}
        onSave={handleSaveReminder}
      />

      <ResetDataModal
        open={resetModalOpen}
        userEmail={authUser.email}
        isMobile={isMobile}
        onClose={() => setResetModalOpen(false)}
        onConfirm={handleResetData}
      />

      <JarvisVoiceHud
        isMobile={isMobile}
        onLedgerChanged={() => refreshAll()}
        onRevertExpense={handleRevertExpense}
      />

      <Toast toast={toast} isMobile={isMobile} onDismiss={() => setToast(null)} />
    </>
  );
}
