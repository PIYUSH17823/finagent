interface FinAgentLoaderProps {
  subtitle?: string;
}

export function FinAgentLoader({
  subtitle = "Waking up your private ledger...",
}: FinAgentLoaderProps) {
  return (
    <div className="fin-loader-screen" role="status" aria-live="polite">
      <div className="fin-loader-card">
        <div className="fin-loader-orb">
          <span className="fin-loader-ring-outer" />
          <span className="fin-loader-ring-inner" />
          <span className="fin-loader-glyph">₹</span>
        </div>
        <div className="fin-loader-title">FinAgent</div>
        <div className="fin-loader-sub">{subtitle}</div>
        <div className="fin-loader-bar">
          <span className="fin-loader-bar-fill" />
        </div>
      </div>
    </div>
  );
}
