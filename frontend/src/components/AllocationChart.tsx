import { useState } from "react";
import type { Bucket } from "../types/finance";
import { BUCKET_PALETTE, formatINR } from "../utils/format";

interface AllocationChartProps {
  buckets: Bucket[];
}

export function AllocationChart({ buckets }: AllocationChartProps) {
  const [hoveredId, setHoveredId] = useState<string | null>(null);

  const total = buckets.reduce((sum, b) => sum + b.balance_rupees, 0);
  const radius = 56;
  const circumference = 2 * Math.PI * radius;

  let offsetAccumulator = 0;
  const segments = buckets.map((b, i) => {
    const fraction = total > 0 ? b.balance_rupees / total : 0;
    const strokeLength = fraction * circumference;
    const dashOffset = -offsetAccumulator;
    offsetAccumulator += strokeLength;
    return {
      bucket: b,
      color: BUCKET_PALETTE[i % BUCKET_PALETTE.length],
      fraction,
      strokeLength,
      dashOffset,
    };
  });

  const activeSegment = segments.find((s) => s.bucket.id === hoveredId);

  return (
    <div className="card">
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "baseline", marginBottom: 14 }}>
        <h3 style={{ margin: 0, fontSize: 16 }}>Balance Distribution</h3>
        <span className="muted">Live bucket share</span>
      </div>

      {total <= 0 ? (
        <div className="muted" style={{ padding: "28px 0", textAlign: "center" }}>
          Allocate your salary or income to visualize bucket distribution.
        </div>
      ) : (
        <div style={{ display: "grid", gridTemplateColumns: "156px 1fr", gap: 18, alignItems: "center" }}>
          <div style={{ position: "relative", width: 152, height: 152, margin: "0 auto" }}>
            <svg width="152" height="152" viewBox="0 0 152 152">
              <circle
                cx="76"
                cy="76"
                r={radius}
                fill="none"
                stroke="#f1f5f9"
                strokeWidth="18"
              />
              <g transform="rotate(-90 76 76)">
                {segments.map((seg) =>
                  seg.strokeLength > 0 ? (
                    <circle
                      key={seg.bucket.id}
                      cx="76"
                      cy="76"
                      r={radius}
                      fill="none"
                      stroke={seg.color}
                      strokeWidth={hoveredId === seg.bucket.id ? 22 : 18}
                      strokeDasharray={`${seg.strokeLength} ${circumference}`}
                      strokeDashoffset={seg.dashOffset}
                      style={{ cursor: "pointer", transition: "stroke-width 0.15s ease" }}
                      onMouseEnter={() => setHoveredId(seg.bucket.id)}
                      onMouseLeave={() => setHoveredId(null)}
                    />
                  ) : null
                )}
              </g>
            </svg>
            <div
              style={{
                position: "absolute",
                inset: 0,
                display: "flex",
                flexDirection: "column",
                alignItems: "center",
                justifyContent: "center",
                textAlign: "center",
                pointerEvents: "none",
              }}
            >
              <span style={{ fontSize: 11, color: "var(--text-muted)" }}>
                {activeSegment ? activeSegment.bucket.name : "Available"}
              </span>
              <strong className="tabular" style={{ fontSize: 14 }}>
                {formatINR(activeSegment ? activeSegment.bucket.balance_rupees : total)}
              </strong>
            </div>
          </div>

          <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
            {segments.map((seg) => (
              <div
                key={seg.bucket.id}
                onMouseEnter={() => setHoveredId(seg.bucket.id)}
                onMouseLeave={() => setHoveredId(null)}
                style={{
                  display: "flex",
                  justifyContent: "space-between",
                  alignItems: "center",
                  fontSize: 12,
                  padding: "4px 6px",
                  borderRadius: 6,
                  background:
                    hoveredId === seg.bucket.id
                      ? "#fff7ed"
                      : "transparent",
                }}
              >
                <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                  <span
                    style={{
                      width: 9,
                      height: 9,
                      borderRadius: 99,
                      background: seg.color,
                      display: "inline-block",
                    }}
                  />
                  <span>{seg.bucket.name}</span>
                </div>
                <span className="tabular muted">
                  {Math.round(seg.fraction * 100)}% · {formatINR(seg.bucket.balance_rupees)}
                </span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
