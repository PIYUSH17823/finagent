import { FormEvent, useEffect, useState } from "react";
import { Bell, X } from "lucide-react";
import type { ReminderStatus } from "../types/finance";

interface ReminderModalProps {
  open: boolean;
  reminder: ReminderStatus | null;
  isMobile?: boolean;
  onClose: () => void;
  onSave: (payload: { enabled: boolean; reminder_time_hhmm: string }) => Promise<void>;
}

export function ReminderModal({
  open,
  reminder,
  isMobile = false,
  onClose,
  onSave,
}: ReminderModalProps) {
  const [enabled, setEnabled] = useState(true);
  const [time, setTime] = useState("21:30");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!reminder) return;
    setEnabled(reminder.enabled);
    setTime(reminder.reminder_time_hhmm);
  }, [reminder]);

  if (!open) return null;

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    try {
      await onSave({ enabled, reminder_time_hhmm: time });
      onClose();
    } finally {
      setBusy(false);
    }
  }

  async function requestBrowserNotify() {
    if (typeof Notification === "undefined") return;
    const perm = await Notification.requestPermission();
    if (perm === "granted") {
      new Notification("FinAgent Reminder Enabled", {
        body: `I'll remind you at ${time} daily to log your expenses.`,
      });
    }
  }

  return (
    <div
      className={isMobile ? "bottom-sheet-backdrop" : "modal-backdrop"}
      onClick={onClose}
    >
      <div
        className={isMobile ? "bottom-sheet" : "drawer"}
        onClick={(e) => e.stopPropagation()}
      >
        {isMobile && <div className="sheet-handle" />}
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 16 }}>
          <h2 style={{ margin: 0, fontSize: 18, display: "flex", alignItems: "center", gap: 8 }}>
            <Bell size={18} color="#f97316" /> Daily Check-In Reminder
          </h2>
          <button className="btn btn-secondary" onClick={onClose}>
            <X size={15} />
          </button>
        </div>

        {reminder && (
          <div className="alert alert-info" style={{ fontSize: 13 }}>
            {reminder.message}
          </div>
        )}

        <form onSubmit={handleSubmit}>
          <label style={{ display: "flex", alignItems: "center", gap: 8, fontSize: 14, marginBottom: 14 }}>
            <input
              type="checkbox"
              checked={enabled}
              onChange={(e) => setEnabled(e.target.checked)}
            />
            Enable daily expense check-in reminder
          </label>

          <div className="field">
            <label>Reminder Time ({reminder?.timezone_name ?? "Asia/Kolkata"})</label>
            <input
              className="input tabular"
              type="time"
              value={time}
              onChange={(e) => setTime(e.target.value)}
              required
            />
          </div>

          {"Notification" in window && (
            <button
              type="button"
              className="btn btn-secondary"
              style={{ width: "100%", marginBottom: 12 }}
              onClick={() => void requestBrowserNotify()}
            >
              Enable Browser Push Alert
            </button>
          )}

          <button type="submit" className="btn btn-primary" style={{ width: "100%", padding: "11px 14px" }} disabled={busy}>
            {busy ? "Saving..." : "Save Reminder Schedule"}
          </button>
        </form>
      </div>
    </div>
  );
}
