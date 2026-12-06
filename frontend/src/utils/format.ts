import type { BucketKind } from "../types/finance";

export const formatINR = (val: number): string =>
  `₹${val.toLocaleString("en-IN", { maximumFractionDigits: 2 })}`;

export const formatSignedINR = (val: number): string => {
  const prefix = val > 0 ? "+" : val < 0 ? "-" : "";
  return `${prefix}${formatINR(Math.abs(val))}`;
};

export const formatShortDate = (iso: string): string => {
  const d = new Date(iso);
  return d.toLocaleDateString("en-IN", {
    day: "2-digit",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
  });
};

export const kindMeta: Record<
  BucketKind,
  { label: string; color: string; tint: string }
> = {
  fixed_obligation: {
    label: "Obligation",
    color: "#6d28d9",
    tint: "#f5f3ff",
  },
  flexible: {
    label: "Flexible",
    color: "#c2410c",
    tint: "#fff7ed",
  },
  investment: {
    label: "Investment",
    color: "#047857",
    tint: "#ecfdf5",
  },
  goal: {
    label: "Goal",
    color: "#be185d",
    tint: "#fdf2f8",
  },
};

export const BUCKET_PALETTE = [
  "#f97316",
  "#0ea5e9",
  "#10b981",
  "#8b5cf6",
  "#ec4899",
  "#f59e0b",
  "#14b8a6",
  "#6366f1",
];
