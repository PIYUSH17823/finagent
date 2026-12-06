import { FormEvent, useEffect, useRef, useState } from "react";
import {
  Bot,
  ChevronDown,
  ChevronUp,
  Cpu,
  Lock,
  Mic,
  RotateCcw,
  Send,
  Sparkles,
  Square,
  Volume2,
  VolumeX,
  Wrench,
} from "lucide-react";
import { api } from "../api/client";
import { useVoiceAgent } from "../hooks/useVoiceAgent";
import type { AgentChatResponse, AgentStatus } from "../types/finance";
import { formatINR } from "../utils/format";

interface ChatEntry {
  id: number;
  role: "user" | "agent";
  text: string;
  response?: AgentChatResponse;
  reverted?: boolean;
}

interface AgentChatPanelProps {
  agentStatus: AgentStatus | null;
  onLedgerChanged: () => Promise<void>;
  onRevertExpense: (expenseId: string) => Promise<void>;
  compact?: boolean;
  autoStartVoiceSignal?: number;
}

const SAMPLE_PROMPTS = [
  "Hey JARVIS",
  "Got ₹50,000 salary",
  "Spent ₹450 on petrol at IndianOil",
  "Undo last expense",
  "Show my daily spend snapshot",
];

export function AgentChatPanel({
  agentStatus,
  onLedgerChanged,
  onRevertExpense,
  compact = false,
  autoStartVoiceSignal = 0,
}: AgentChatPanelProps) {
  const [messages, setMessages] = useState<ChatEntry[]>([
    {
      id: 1,
      role: "agent",
      text:
        "JARVIS online, Piyush. Tap the glowing Mic (or the floating orb from any screen) to log expenses by voice. " +
        "Made a slip? Tap Revert on any committed transaction or just say 'undo'.",
    },
  ]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [openTraceIds, setOpenTraceIds] = useState<Record<number, boolean>>({});
  const [activePendingId, setActivePendingId] = useState<string | undefined>();

  const speakRef = useRef<(t: string) => void>(() => {});

  async function handleAgentResponse(res: AgentChatResponse) {
    if (res.pending_overflow) {
      setActivePendingId(res.pending_overflow.pending_overflow_id);
    } else if (
      res.action_status === "COMMITTED" ||
      res.action_status === "CANCELLED" ||
      res.action_status === "REVERSED"
    ) {
      setActivePendingId(undefined);
    }

    const botMsg: ChatEntry = {
      id: Date.now() + 1,
      role: "agent",
      text: res.reply,
      response: res,
    };
    setMessages((prev) => [...prev, botMsg]);
    speakRef.current(res.reply);

    if (res.ledger_changed) {
      await onLedgerChanged();
    }
  }

  async function sendMessage(text: string, explicitPendingId?: string) {
    const trimmed = text.trim();
    if (!trimmed || busy) return;

    const userMsg: ChatEntry = { id: Date.now(), role: "user", text: trimmed };
    setMessages((prev) => [...prev, userMsg]);
    setInput("");
    setBusy(true);

    try {
      const res = await api.chatWithAgent(trimmed, explicitPendingId ?? activePendingId);
      await handleAgentResponse(res);
    } catch (err) {
      setMessages((prev) => [
        ...prev,
        {
          id: Date.now() + 2,
          role: "agent",
          text: err instanceof Error ? err.message : "Agent request failed.",
        },
      ]);
    } finally {
      setBusy(false);
    }
  }

  async function sendAudioClip(blob: Blob) {
    if (busy) return;
    setMessages((prev) => [
      ...prev,
      { id: Date.now(), role: "user", text: "🎙️ [Voice command sent]" },
    ]);
    setBusy(true);
    try {
      const res = await api.sendVoiceToAgent(blob, activePendingId);
      await handleAgentResponse(res);
    } catch (err) {
      setMessages((prev) => [
        ...prev,
        {
          id: Date.now() + 2,
          role: "agent",
          text: err instanceof Error ? err.message : "Voice upload failed.",
        },
      ]);
    } finally {
      setBusy(false);
    }
  }

  const voice = useVoiceAgent({
    onTranscriptReady: (text) => {
      void sendMessage(text);
    },
    onAudioClipReady: (blob) => {
      void sendAudioClip(blob);
    },
  });

  speakRef.current = voice.speak;

  useEffect(() => {
    if (autoStartVoiceSignal > 0 && !voice.listening) {
      void voice.startListening();
    }
  }, [autoStartVoiceSignal]);

  function handleSubmit(e: FormEvent) {
    e.preventDefault();
    void sendMessage(input);
  }

  return (
    <div className="card animate-in" style={{ display: "flex", flexDirection: "column", gap: 14 }}>
      <div
        style={{
          display: "flex",
          flexWrap: "wrap",
          justifyContent: "space-between",
          alignItems: "center",
          gap: 10,
          paddingBottom: 12,
          borderBottom: "1px solid var(--border-subtle)",
        }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: 9 }}>
          <div className="brand-mark" style={{ width: 32, height: 32 }}>
            <Bot size={17} />
          </div>
          <div>
            <div style={{ fontWeight: 700, fontSize: 15 }}>J.A.R.V.I.S Finance Agent</div>
            <div className="muted" style={{ fontSize: 12 }}>
              Voice &amp; Chat · Reversible Ledger · Tool Trace
            </div>
          </div>
        </div>

        <div style={{ display: "flex", flexWrap: "wrap", alignItems: "center", gap: 6 }}>
          {voice.hasTTS && (
            <button
              type="button"
              className={`btn ${voice.voiceReplyEnabled ? "btn-emerald" : "btn-secondary"}`}
              style={{ padding: "5px 10px", fontSize: 12 }}
              onClick={() => {
                if (voice.voiceReplyEnabled) voice.stopSpeaking();
                voice.setVoiceReplyEnabled((v) => !v);
              }}
              title="Toggle spoken voice replies"
            >
              {voice.voiceReplyEnabled ? <Volume2 size={13} /> : <VolumeX size={13} />}
              {voice.voiceReplyEnabled ? "Speak On" : "Muted"}
            </button>
          )}
          {voice.hasSpeechApi && voice.hasMediaRecorder && (
            <div className="segmented-control">
              <button
                type="button"
                className={`seg-btn ${voice.captureMode === "browser" ? "active" : ""}`}
                onClick={() => voice.setCaptureMode("browser")}
              >
                Live STT
              </button>
              <button
                type="button"
                className={`seg-btn ${voice.captureMode === "audio_upload" ? "active" : ""}`}
                onClick={() => voice.setCaptureMode("audio_upload")}
              >
                Audio API
              </button>
            </div>
          )}
          <span className="badge">
            <Cpu size={12} />{" "}
            {agentStatus?.effective_mode === "gemini"
              ? `Gemini (${agentStatus.model})`
              : "Offline Mock"}
          </span>
        </div>
      </div>

      {voice.listening && (
        <div
          className="alert alert-info"
          style={{
            marginBottom: 0,
            padding: "10px 12px",
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
            gap: 10,
          }}
        >
          <span style={{ display: "flex", alignItems: "center", gap: 8, fontSize: 13 }}>
            <span className="live-dot" style={{ background: "#f97316" }} />
            {voice.interimText ? `"${voice.interimText}"` : "Listening... speak now (en-IN)"}
          </span>
          <button
            type="button"
            className="btn btn-danger"
            style={{ padding: "4px 9px", fontSize: 11 }}
            onClick={voice.stopListening}
          >
            <Square size={11} /> Stop
          </button>
        </div>
      )}

      {voice.voiceError && (
        <div className="alert alert-error" style={{ marginBottom: 0, padding: "9px 12px", fontSize: 12.5 }}>
          {voice.voiceError}
        </div>
      )}

      <div className="mobile-chip-row">
        {SAMPLE_PROMPTS.map((p) => (
          <button
            key={p}
            type="button"
            className="mobile-chip"
            onClick={() => void sendMessage(p)}
          >
            <Sparkles size={12} color="#f97316" /> {p}
          </button>
        ))}
      </div>

      <div
        style={{
          display: "flex",
          flexDirection: "column",
          gap: 10,
          maxHeight: compact ? 340 : 440,
          overflowY: "auto",
          paddingRight: 4,
        }}
      >
        {messages.map((m) => {
          const isUser = m.role === "user";
          const traceOpen = !!openTraceIds[m.id];
          const po = m.response?.pending_overflow;
          const revId = m.response?.reversible_expense_id;

          return (
            <div
              key={m.id}
              style={{
                alignSelf: isUser ? "flex-end" : "flex-start",
                maxWidth: "90%",
                background: isUser ? "#18181b" : "#f8fafc",
                color: isUser ? "#ffffff" : "var(--text-primary)",
                border: isUser ? "none" : "1px solid var(--border-subtle)",
                borderRadius: isUser ? "16px 16px 4px 16px" : "16px 16px 16px 4px",
                padding: "11px 14px",
                fontSize: 13.5,
                whiteSpace: "pre-line",
              }}
            >
              <div>{m.text}</div>

              {/* 1-Tap Undo / Revert inside chat bubble */}
              {revId && !m.reverted && (
                <div style={{ marginTop: 9 }}>
                  <button
                    type="button"
                    className="btn btn-danger"
                    style={{ padding: "5px 10px", fontSize: 11.5 }}
                    onClick={async () => {
                      await onRevertExpense(revId);
                      setMessages((prev) =>
                        prev.map((item) =>
                          item.id === m.id ? { ...item, reverted: true } : item
                        )
                      );
                    }}
                  >
                    <RotateCcw size={12} /> Mistake? Revert Transaction
                  </button>
                </div>
              )}
              {m.reverted && (
                <div style={{ marginTop: 7, fontSize: 11.5, color: "var(--emerald)", fontWeight: 600 }}>
                  ✓ Reverted — funds restored cleanly.
                </div>
              )}

              {po && (
                <div
                  style={{
                    marginTop: 10,
                    paddingTop: 10,
                    borderTop: "1px solid var(--border-subtle)",
                    display: "flex",
                    flexWrap: "wrap",
                    gap: 6,
                  }}
                >
                  {po.suggested_fallbacks
                    .filter((f) => f.can_cover_full)
                    .map((fb, idx) => (
                      <button
                        key={fb.bucket_id}
                        type="button"
                        className={
                          idx === 0 && !fb.is_protected
                            ? "btn btn-primary"
                            : "btn btn-secondary"
                        }
                        style={{ padding: "6px 10px", fontSize: 12 }}
                        onClick={() =>
                          void sendMessage(
                            `Deduct from ${fb.bucket_name}`,
                            po.pending_overflow_id
                          )
                        }
                      >
                        {fb.is_protected && <Lock size={11} />}
                        Use {fb.bucket_name} ({formatINR(fb.available_rupees)})
                      </button>
                    ))}
                  <button
                    type="button"
                    className="btn btn-danger"
                    style={{ padding: "6px 10px", fontSize: 12 }}
                    onClick={() =>
                      void sendMessage("Cancel this expense", po.pending_overflow_id)
                    }
                  >
                    Cancel
                  </button>
                </div>
              )}

              {m.response && m.response.tool_traces.length > 0 && (
                <div style={{ marginTop: 8 }}>
                  <button
                    type="button"
                    onClick={() =>
                      setOpenTraceIds((prev) => ({ ...prev, [m.id]: !traceOpen }))
                    }
                    style={{
                      background: "transparent",
                      border: "none",
                      padding: 0,
                      color: "var(--accent-text)",
                      fontSize: 11.5,
                      fontWeight: 600,
                      cursor: "pointer",
                      display: "inline-flex",
                      alignItems: "center",
                      gap: 4,
                    }}
                  >
                    <Wrench size={11} /> Agent &amp; Tool Trace (
                    {m.response.tool_traces.length} steps)
                    {traceOpen ? <ChevronUp size={12} /> : <ChevronDown size={12} />}
                  </button>

                  {traceOpen && (
                    <div
                      style={{
                        marginTop: 8,
                        padding: 10,
                        borderRadius: 10,
                        background: "#ffffff",
                        border: "1px solid var(--border-subtle)",
                        display: "flex",
                        flexDirection: "column",
                        gap: 6,
                        fontSize: 11.5,
                      }}
                    >
                      {m.response.tool_traces.map((t, idx) => (
                        <div
                          key={`${t.agent_name}-${idx}`}
                          style={{
                            borderBottom:
                              idx < m.response!.tool_traces.length - 1
                                ? "1px solid #f1f5f9"
                                : "none",
                            paddingBottom: 5,
                          }}
                        >
                          <div style={{ display: "flex", justifyContent: "space-between", fontWeight: 700 }}>
                            <span>
                              {idx + 1}. {t.agent_name} → <code>{t.tool_name}</code>
                            </span>
                            <span className="tabular muted">{t.duration_ms} ms</span>
                          </div>
                          <div className="muted" style={{ fontSize: 11 }}>
                            {t.result_summary}
                          </div>
                          {Object.keys(t.arguments).length > 0 && (
                            <code
                              style={{
                                display: "block",
                                marginTop: 2,
                                fontSize: 10.5,
                                color: "#4b5563",
                                wordBreak: "break-word",
                              }}
                            >
                              args: {JSON.stringify(t.arguments)}
                            </code>
                          )}
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              )}
            </div>
          );
        })}
      </div>

      <form onSubmit={handleSubmit} style={{ display: "flex", gap: 8, alignItems: "center" }}>
        <button
          type="button"
          className={`btn ${voice.listening ? "btn-primary mic-btn-active" : "btn-emerald"}`}
          style={{ padding: "10px 12px", borderRadius: 12 }}
          onClick={() => {
            if (voice.listening) {
              voice.stopListening();
            } else {
              void voice.startListening();
            }
          }}
          disabled={busy}
          title={voice.listening ? "Stop listening" : "Speak to JARVIS"}
        >
          {voice.listening ? <Square size={16} /> : <Mic size={16} />}
        </button>

        <input
          className="input"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="Speak or type: 'Spent ₹450 on petrol' or 'Undo'..."
          disabled={busy}
        />

        <button type="submit" className="btn btn-primary" disabled={busy || !input.trim()}>
          <Send size={15} /> {busy ? "..." : "Send"}
        </button>
      </form>
    </div>
  );
}
