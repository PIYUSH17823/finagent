import { useState } from "react";
import { AlertTriangle, X } from "lucide-react";

interface ResetDataModalProps {
  open: boolean;
  userEmail: string;
  isMobile?: boolean;
  onClose: () => void;
  onConfirm: () => Promise<void>;
}

export function ResetDataModal({
  open,
  userEmail,
  isMobile = false,
  onClose,
  onConfirm,
}: ResetDataModalProps) {
  const [busy, setBusy] = useState(false);

  if (!open) return null;

  async function handleConfirm() {
    setBusy(true);
    try {
      await onConfirm();
      onClose();
    } finally {
      setBusy(false);
    }
  }

  return (
    <div
      className={isMobile ? "bottom-sheet-backdrop" : "modal-backdrop"}
      onClick={() => !busy && onClose()}
    >
      <div
        className={isMobile ? "bottom-sheet" : "card"}
        style={
          isMobile
            ? undefined
            : {
                width: "min(440px, 92vw)",
                margin: "auto",
                padding: 24,
              }
        }
        onClick={(e) => e.stopPropagation()}
      >
        {isMobile && <div className="sheet-handle" />}
        <div
          style={{
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
            marginBottom: 12,
          }}
        >
          <h3 style={{ margin: 0, fontSize: 17, display: "flex", alignItems: "center", gap: 8, color: "#be123c" }}>
            <AlertTriangle size={18} /> Reset All Account Data?
          </h3>
          <button
            type="button"
            className="btn btn-secondary"
            disabled={busy}
            onClick={onClose}
          >
            <X size={15} />
          </button>
        </div>

        <p style={{ fontSize: 13.5, lineHeight: 1.55, margin: "0 0 12px" }}>
          This will permanently delete all expenses, income allocations, cash lots,
          custom goals, JARVIS memories, and check-ins for{" "}
          <strong>{userEmail}</strong>, and reset your wallet to clean ₹0 generic
          buckets.
        </p>
        <div
          style={{
            background: "#fff1f2",
            border: "1px solid #fecdd3",
            borderRadius: 10,
            padding: "9px 12px",
            fontSize: 12,
            color: "#9f1239",
            marginBottom: 16,
          }}
        >
          This action cannot be undone. Other users&apos; accounts are not affected.
        </div>

        <div style={{ display: "flex", gap: 8 }}>
          <button
            type="button"
            className="btn btn-secondary"
            style={{ flex: 1, padding: "11px 12px" }}
            disabled={busy}
            onClick={onClose}
          >
            Cancel
          </button>
          <button
            type="button"
            className="btn btn-danger"
            style={{ flex: 1, padding: "11px 12px" }}
            disabled={busy}
            onClick={() => void handleConfirm()}
          >
            {busy ? "Resetting..." : "Yes, Wipe & Reset"}
          </button>
        </div>
      </div>
    </div>
  );
}
