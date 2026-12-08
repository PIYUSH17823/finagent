import { useState } from "react";
import {
  ArrowLeftRight,
  Bot,
  Brain,
  LayoutDashboard,
  Layers,
  LogOut,
  PlusCircle,
  ReceiptText,
  RotateCcw,
  Smartphone,
  Sparkles,
} from "lucide-react";
import type { AuthUser } from "../types/finance";

export type NavTab = "overview" | "agent" | "insights" | "buckets" | "ledger" | "rebalance";

interface SidebarProps {
  user: AuthUser;
  activeTab: NavTab;
  onSelectTab: (tab: NavTab) => void;
  onOpenNewBucket: () => void;
  onSwitchToPhone: () => void;
  onLogout: () => void;
  onResetData: () => Promise<void>;
  pendingCount: number;
}

export function Sidebar({
  user,
  activeTab,
  onSelectTab,
  onOpenNewBucket,
  onSwitchToPhone,
  onLogout,
  onResetData,
  pendingCount,
}: SidebarProps) {
  const [confirmReset, setConfirmReset] = useState(false);
  const navItems: { id: NavTab; label: string; icon: typeof LayoutDashboard }[] = [
    { id: "overview", label: "Overview", icon: LayoutDashboard },
    { id: "agent", label: "J.A.R.V.I.S Voice & Chat", icon: Bot },
    { id: "insights", label: "Coach & Insights", icon: Brain },
    { id: "buckets", label: "Buckets & Cash", icon: Layers },
    { id: "rebalance", label: "Income & Rebalance", icon: ArrowLeftRight },
    { id: "ledger", label: "Transactions & Audit", icon: ReceiptText },
  ];

  return (
    <aside className="sidebar">
      <div>
        <div className="brand">
          <div className="brand-mark">
            <Sparkles size={18} />
          </div>
          <div>
            <div style={{ fontWeight: 700, fontSize: 16, letterSpacing: "-0.01em" }}>
              FinAgent
            </div>
            <div style={{ fontSize: 11, color: "var(--accent-text)", fontWeight: 600 }}>
              Personal Finance OS
            </div>
          </div>
        </div>

        <nav className="nav-list">
          {navItems.map((item) => {
            const Icon = item.icon;
            return (
              <button
                key={item.id}
                className={`nav-item ${activeTab === item.id ? "active" : ""}`}
                onClick={() => onSelectTab(item.id)}
              >
                <Icon size={17} />
                <span style={{ flex: 1 }}>{item.label}</span>
                {item.id === "overview" && pendingCount > 0 && (
                  <span className="pill pill-low">{pendingCount}</span>
                )}
              </button>
            );
          })}
        </nav>

        <div
          style={{
            marginTop: 18,
            paddingTop: 16,
            borderTop: "1px solid var(--border-subtle)",
            display: "flex",
            flexDirection: "column",
            gap: 8,
          }}
        >
          <button
            className="btn btn-secondary"
            style={{ width: "100%", justifyContent: "flex-start" }}
            onClick={onOpenNewBucket}
          >
            <PlusCircle size={15} /> Create Custom Bucket
          </button>
          <button
            className="btn btn-secondary"
            style={{ width: "100%", justifyContent: "flex-start" }}
            onClick={onSwitchToPhone}
          >
            <Smartphone size={15} color="#f97316" /> Preview Phone UI
          </button>
        </div>
      </div>

      <div
        style={{
          background: "#fff7ed",
          border: "1px solid #fed7aa",
          borderRadius: 12,
          padding: 12,
          fontSize: 12,
        }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: 6, fontWeight: 700, color: "#9a3412" }}>
          <Brain size={14} color="#ea580c" /> {user.full_name}
        </div>
        <div style={{ color: "#7c2d12", marginTop: 2, fontSize: 11.5, wordBreak: "break-all" }}>
          {user.email}
        </div>
        <div style={{ display: "flex", gap: 6, marginTop: 10 }}>
          <button
            type="button"
            className="btn btn-secondary"
            style={{ flex: 1, padding: "7px 8px", fontSize: 12 }}
            onClick={onLogout}
          >
            <LogOut size={13} /> Sign Out
          </button>
          {!confirmReset ? (
            <button
              type="button"
              className="btn btn-secondary"
              style={{ padding: "7px 9px", fontSize: 12, color: "#be123c" }}
              title="Reset all my data to ₹0"
              onClick={() => setConfirmReset(true)}
            >
              <RotateCcw size={13} />
            </button>
          ) : (
            <button
              type="button"
              className="btn btn-danger"
              style={{ padding: "7px 9px", fontSize: 11.5 }}
              onClick={async () => {
                setConfirmReset(false);
                await onResetData();
              }}
            >
              Wipe ₹0?
            </button>
          )}
        </div>
      </div>
    </aside>
  );
}
