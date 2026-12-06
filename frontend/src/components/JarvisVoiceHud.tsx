import { FormEvent, useRef, useState } from "react";
import {
  Lock,
  Mic,
  RotateCcw,
  Send,
  Sparkles,
  Square,
  Volume2,
  VolumeX,
  X,
} from "lucide-react";
import { api } from "../api/client";
import { useVoiceAgent } from "../hooks/useVoiceAgent";
import type { AgentChatResponse } from "../types/finance";
import { formatINR } from "../utils/format";

interface JarvisVoiceHudProps {
  isMobile: boolean;
  onLedgerChanged: () => Promise<void>;
  onRevertExpense: (expenseId: string) => Promise<void>;
}

export function JarvisVoiceHud({
  isMobile,
  onLedgerChanged,
  onRevertExpense,
}: JarvisVoiceHudProps) {
  const [hudOpen, setHudOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [lastHeard, setLastHeard] = useState<string>("");
  const [lastResponse, setLastResponse] = useState<AgentChatResponse | null>(null);
  const [reverted, setReverted] = useState(false);
  const [activePendingId, setActivePendingId] = useState<string | undefined>();
  const [draftText, setDraftText] = useState("");

  const speakRef = useRef<(text: string) => void>(() => {});

  async function processResponse(res: AgentChatResponse) {
    setLastResponse(res);
    setReverted(false);
    if (res.pending_overflow) {
      setActivePendingId(res.pending_overflow.pending_overflow_id);
    } else if (
      res.action_status === "COMMITTED" ||
      res.action_status === "CANCELLED" ||
      res.action_status === "REVERSED"
    ) {
      setActivePendingId(undefined);
    }
    speakRef.current(res.reply);
    if (res.ledger_changed) {
      await onLedgerChanged();
    }
  }

  async function sendText(text: string, explicitPendingId?: string) {
    setBusy(true);
    setLastHeard(text);
    try {
      const res = await api.chatWithAgent(text, explicitPendingId ?? activePendingId);
      await processResponse(res);
    } catch (err) {
      setLastResponse({
        reply: err instanceof Error ? err.message : "JARVIS hit a snag.",
        intent: "general_help",
        mode_used: "mock",
        action_status: "INFO",
        warnings: [],
        pending_overflow: null,
        tool_traces: [],
        ledger_changed: false,
      });
    } finally {
      setBusy(false);
    }
  }

  async function sendAudio(blob: Blob) {
    setBusy(true);
    setLastHeard("🎙️ Voice clip");
    try {
      const res = await api.sendVoiceToAgent(blob, activePendingId);
      await processResponse(res);
    } catch (err) {
      setLastResponse({
        reply: err instanceof Error ? err.message : "Audio upload failed.",
        intent: "general_help",
        mode_used: "mock",
        action_status: "INFO",
        warnings: [],
        pending_overflow: null,
        tool_traces: [],
        ledger_changed: false,
      });
    } finally {
      setBusy(false);
    }
  }

  const voice = useVoiceAgent({
    onTranscriptReady: (t) => void sendText(t),
    onAudioClipReady: (b) => void sendAudio(b),
  });
  speakRef.current = voice.speak;

  function handleOrbClick() {
    setHudOpen(true);
    if (voice.listening) {
      voice.stopListening();
    } else {
      void voice.startListening();
    }
  }

  function handleDraftSubmit(e: FormEvent) {
    e.preventDefault();
    const cleaned = draftText.trim();
    if (!cleaned || busy) return;
    setDraftText("");
    void sendText(cleaned);
  }

  const po = lastResponse?.pending_overflow;
  const revId = lastResponse?.reversible_expense_id;

  return (
    <>
      {hudOpen && (
        <div className={`jarvis-hud ${isMobile ? "jarvis-hud-mobile" : ""}`}>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 10 }}>
            <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
              <span className="live-dot" style={{ background: voice.listening ? "#f97316" : "#10b981" }} />
              <strong style={{ fontSize: 13, letterSpacing: "0.03em" }}>
                J.A.R.V.I.S · {voice.listening ? "LISTENING" : busy ? "THINKING" : "STANDBY"}
              </strong>
            </div>
            <div style={{ display: "flex", gap: 6 }}>
              {voice.hasTTS && (
                <button
                  type="button"
                  className="jarvis-mini-btn"
                  onClick={() => {
                    if (voice.voiceReplyEnabled) voice.stopSpeaking();
                    voice.setVoiceReplyEnabled((v) => !v);
                  }}
                  title={voice.voiceReplyEnabled ? "Mute JARVIS" : "Unmute JARVIS"}
                >
                  {voice.voiceReplyEnabled ? <Volume2 size={13} /> : <VolumeX size={13} />}
                </button>
              )}
              <button
                type="button"
                className="jarvis-mini-btn"
                onClick={() => {
                  voice.stopListening();
                  voice.stopSpeaking();
                  setHudOpen(false);
                }}
                title="Close HUD"
              >
                <X size={13} />
              </button>
            </div>
          </div>

          {voice.listening && (
            <div className="jarvis-wave-row">
              <span /><span /><span /><span /><span />
              <span className="jarvis-transcript">
                {voice.interimText ? `"${voice.interimText}"` : "Speak naturally (e.g. 'Spent 450 on petrol')..."}
              </span>
            </div>
          )}

          {!voice.listening && lastHeard && (
            <div style={{ fontSize: 11.5, color: "#a1a1aa", marginBottom: 6 }}>
              You: “{lastHeard}”
            </div>
          )}

          {voice.voiceError && (
            <div style={{ fontSize: 12, color: "#fda4af", marginBottom: 8 }}>
              {voice.voiceError}
            </div>
          )}

          {lastResponse && (
            <div style={{ fontSize: 13, lineHeight: 1.45, color: "#f4f4f5", whiteSpace: "pre-line" }}>
              {lastResponse.reply}
            </div>
          )}

          {!lastResponse && !voice.listening && (
            <div style={{ fontSize: 12.5, color: "#d4d4d8", display: "flex", alignItems: "center", gap: 6 }}>
              <Sparkles size={13} color="#fb923c" /> Tap the orb anytime to speak an expense, check balances, or say “undo”.
            </div>
          )}

          {po && (
            <div style={{ display: "flex", flexWrap: "wrap", gap: 6, marginTop: 10 }}>
              {po.suggested_fallbacks
                .filter((f) => f.can_cover_full)
                .map((fb) => (
                  <button
                    key={fb.bucket_id}
                    type="button"
                    className="btn btn-primary"
                    style={{ padding: "5px 10px", fontSize: 11.5 }}
                    onClick={() =>
                      void sendText(`Deduct from ${fb.bucket_name}`, po.pending_overflow_id)
                    }
                  >
                    {fb.is_protected && <Lock size={11} />}
                    {fb.bucket_name} ({formatINR(fb.available_rupees)})
                  </button>
                ))}
              <button
                type="button"
                className="btn btn-danger"
                style={{ padding: "5px 10px", fontSize: 11.5 }}
                onClick={() => void sendText("Cancel", po.pending_overflow_id)}
              >
                Cancel
              </button>
            </div>
          )}

          {revId && !reverted && (
            <div style={{ marginTop: 10, display: "flex", gap: 8 }}>
              <button
                type="button"
                className="btn btn-danger"
                style={{ padding: "5px 10px", fontSize: 11.5 }}
                onClick={async () => {
                  await onRevertExpense(revId);
                  setReverted(true);
                  voice.speak("Transaction reverted cleanly.");
                }}
              >
                <RotateCcw size={12} /> Mistake? Revert This
              </button>
            </div>
          )}
          {reverted && (
            <div style={{ marginTop: 8, fontSize: 11.5, color: "#6ee7b7" }}>
              ✓ Reverted — funds restored to buckets.
            </div>
          )}

          <form
            onSubmit={handleDraftSubmit}
            style={{
              display: "flex",
              gap: 6,
              marginTop: 10,
              paddingTop: 10,
              borderTop: "1px solid rgba(255, 255, 255, 0.12)",
            }}
          >
            <input
              value={draftText}
              onChange={(e) => setDraftText(e.target.value)}
              placeholder="Or type: Spent 450 on petrol..."
              disabled={busy}
              style={{
                flex: 1,
                minWidth: 0,
                background: "rgba(255, 255, 255, 0.08)",
                border: "1px solid rgba(255, 255, 255, 0.16)",
                borderRadius: 10,
                padding: "7px 10px",
                color: "#f4f4f5",
                fontSize: 12.5,
                outline: "none",
              }}
            />
            <button
              type="submit"
              disabled={busy || !draftText.trim()}
              className="btn btn-primary"
              style={{ padding: "7px 10px", fontSize: 12 }}
              title="Send to JARVIS"
            >
              <Send size={13} />
            </button>
          </form>
        </div>
      )}

      {/* Futuristic Floating JARVIS Arc-Orb */}
      <button
        type="button"
        className={`jarvis-orb ${voice.listening ? "listening" : ""} ${
          isMobile ? "jarvis-orb-mobile" : ""
        }`}
        onClick={handleOrbClick}
        aria-label={voice.listening ? "Stop JARVIS listening" : "Talk to JARVIS"}
        title="Tap to speak to JARVIS from anywhere"
      >
        <span className="jarvis-ring jarvis-ring-outer" />
        <span className="jarvis-ring jarvis-ring-inner" />
        <span className="jarvis-core">
          {voice.listening ? <Square size={18} /> : <Mic size={22} />}
        </span>
      </button>
    </>
  );
}
