import { useEffect } from "react";
import { AlertTriangle, CheckCircle2, X, XCircle } from "lucide-react";

export interface ToastMessage {
  id: number;
  type: "info" | "warn" | "error";
  text: string;
}

interface ToastProps {
  toast: ToastMessage | null;
  isMobile?: boolean;
  onDismiss: () => void;
}

export function Toast({ toast, isMobile = false, onDismiss }: ToastProps) {
  useEffect(() => {
    if (!toast) return;
    const delay = toast.type === "info" ? 3500 : 5500;
    const timer = window.setTimeout(onDismiss, delay);
    return () => window.clearTimeout(timer);
  }, [toast, onDismiss]);

  if (!toast) return null;

  const Icon =
    toast.type === "error"
      ? XCircle
      : toast.type === "warn"
      ? AlertTriangle
      : CheckCircle2;

  return (
    <div
      role="status"
      aria-live="polite"
      className={`toast toast-${toast.type} ${isMobile ? "toast-mobile" : ""}`}
    >
      <Icon size={17} style={{ flexShrink: 0, marginTop: 1 }} />
      <span style={{ flex: 1, fontSize: 13, fontWeight: 500 }}>{toast.text}</span>
      <button
        type="button"
        className="toast-close"
        onClick={onDismiss}
        aria-label="Dismiss notification"
      >
        <X size={14} />
      </button>
    </div>
  );
}
