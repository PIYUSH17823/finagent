import { FormEvent, useState } from "react";
import { Lock, Mail, Sparkles, User } from "lucide-react";
import { api, setStoredToken } from "../api/client";
import type { AuthUser } from "../types/finance";

interface AuthScreenProps {
  onAuthenticated: (user: AuthUser) => void;
}

export function AuthScreen({ onAuthenticated }: AuthScreenProps) {
  const [mode, setMode] = useState<"login" | "register">("login");
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setBusy(true);
    try {
      const res =
        mode === "register"
          ? await api.register({ email, full_name: fullName, password })
          : await api.login({ email, password });
      setStoredToken(res.access_token);
      onAuthenticated(res.user);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Authentication failed.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div
      style={{
        minHeight: "100vh",
        display: "grid",
        placeItems: "center",
        padding: 20,
        background: "var(--bg-canvas)",
      }}
    >
      <div className="card animate-in" style={{ width: "min(420px, 100%)", padding: 28 }}>
        <div style={{ display: "flex", alignItems: "center", gap: 12, marginBottom: 18 }}>
          <div className="brand-mark">
            <Sparkles size={19} />
          </div>
          <div>
            <h1 style={{ margin: 0, fontSize: 20, letterSpacing: "-0.02em" }}>FinAgent</h1>
            <div className="muted" style={{ fontSize: 12.5 }}>
              Private AI Personal Finance OS
            </div>
          </div>
        </div>

        <div style={{ display: "flex", gap: 8, marginBottom: 18 }}>
          <button
            type="button"
            className={`btn ${mode === "login" ? "btn-primary" : "btn-secondary"}`}
            style={{ flex: 1 }}
            onClick={() => {
              setMode("login");
              setError(null);
            }}
          >
            Sign In
          </button>
          <button
            type="button"
            className={`btn ${mode === "register" ? "btn-primary" : "btn-secondary"}`}
            style={{ flex: 1 }}
            onClick={() => {
              setMode("register");
              setError(null);
            }}
          >
            Create Account
          </button>
        </div>

        <form onSubmit={handleSubmit}>
          {mode === "register" && (
            <div className="field">
              <label style={{ display: "flex", alignItems: "center", gap: 6 }}>
                <User size={13} /> Full Name
              </label>
              <input
                className="input"
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                placeholder="e.g. Piyush Mahale"
                required
                minLength={2}
              />
            </div>
          )}

          <div className="field">
            <label style={{ display: "flex", alignItems: "center", gap: 6 }}>
              <Mail size={13} /> Email
            </label>
            <input
              className="input"
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="you@example.com"
              required
            />
          </div>

          <div className="field">
            <label style={{ display: "flex", alignItems: "center", gap: 6 }}>
              <Lock size={13} /> Password
            </label>
            <input
              className="input"
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder={mode === "register" ? "At least 6 characters" : "Your password"}
              required
              minLength={mode === "register" ? 6 : 1}
            />
          </div>

          {error && (
            <div
              style={{
                background: "#fff1f2",
                border: "1px solid #fecdd3",
                color: "#be123c",
                borderRadius: 10,
                padding: "9px 12px",
                fontSize: 12.5,
                marginBottom: 14,
              }}
            >
              {error}
            </div>
          )}

          <button
            type="submit"
            disabled={busy}
            className="btn btn-primary"
            style={{ width: "100%", padding: "12px 14px", fontSize: 14 }}
          >
            {busy
              ? "Please wait..."
              : mode === "register"
              ? "Create My Private Wallet"
              : "Sign In to FinAgent"}
          </button>
        </form>

        <div className="muted" style={{ fontSize: 11.5, marginTop: 14, lineHeight: 1.5 }}>
          Each account has isolated buckets, cash lots, JARVIS memory, and daily check-ins.
        </div>
      </div>
    </div>
  );
}
