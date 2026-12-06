import { FormEvent, useEffect, useState } from "react";
import { ArrowLeftRight, Sparkles, Trash2, X } from "lucide-react";
import type { Bucket, BucketKind, CashLot } from "../types/finance";
import { formatINR } from "../utils/format";

interface ExpenseDrawerProps {
  open: boolean;
  buckets: Bucket[];
  cashLots: CashLot[];
  initialBucketId?: string;
  initialPaymentMode?: "bucket" | "cash";
  initialCashLotId?: string;
  isMobile?: boolean;
  onClose: () => void;
  onSubmit: (payload: {
    description: string;
    amount_rupees: number;
    bucket_id: string;
    merchant?: string;
    payment_mode?: "bucket" | "cash";
    cash_lot_id?: string | null;
  }) => Promise<void>;
}

export function ExpenseDrawer({
  open,
  buckets,
  cashLots,
  initialBucketId,
  initialPaymentMode = "bucket",
  initialCashLotId,
  isMobile = false,
  onClose,
  onSubmit,
}: ExpenseDrawerProps) {
  const [description, setDescription] = useState("");
  const [amount, setAmount] = useState("");
  const [bucketId, setBucketId] = useState(initialBucketId ?? "");
  const [merchant, setMerchant] = useState("");
  const [paymentMode, setPaymentMode] = useState<"bucket" | "cash">(initialPaymentMode);
  const [cashLotId, setCashLotId] = useState(initialCashLotId ?? "");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (open) {
      setPaymentMode(initialPaymentMode);
      setCashLotId(initialCashLotId ?? "");
    }
    if (initialBucketId) {
      setBucketId(initialBucketId);
    } else if (!bucketId && buckets.length > 0) {
      const def = buckets.find((b) => b.slug === "normal-expense") ?? buckets[0];
      setBucketId(def.id);
    }
  }, [open, initialBucketId, initialPaymentMode, initialCashLotId, buckets, bucketId]);

  if (!open) return null;

  const activeCashLots = cashLots.filter((l) => l.remaining_rupees > 0);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    try {
      await onSubmit({
        description,
        amount_rupees: Number(amount),
        bucket_id: bucketId,
        merchant: merchant || undefined,
        payment_mode: paymentMode,
        cash_lot_id: paymentMode === "cash" && cashLotId ? cashLotId : null,
      });
      setDescription("");
      setAmount("");
      setMerchant("");
      onClose();
    } finally {
      setBusy(false);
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
          <h2 style={{ margin: 0, fontSize: 18 }}>Log Expense</h2>
          <button className="btn btn-secondary" onClick={onClose}>
            <X size={15} />
          </button>
        </div>

        <form onSubmit={handleSubmit}>
          <div className="field">
            <label>Payment Source</label>
            <div className="segmented-control" style={{ width: "100%" }}>
              <button
                type="button"
                className={`seg-btn ${paymentMode === "bucket" ? "active" : ""}`}
                style={{ flex: 1, padding: "7px 10px" }}
                onClick={() => setPaymentMode("bucket")}
              >
                Bank / UPI Bucket
              </button>
              <button
                type="button"
                className={`seg-btn ${paymentMode === "cash" ? "active" : ""}`}
                style={{ flex: 1, padding: "7px 10px" }}
                onClick={() => setPaymentMode("cash")}
              >
                Physical Cash ({activeCashLots.length})
              </button>
            </div>
          </div>

          {paymentMode === "cash" && (
            <div className="field">
              <label>Deduct From Cash Lot</label>
              <select
                className="select"
                value={cashLotId}
                onChange={(e) => setCashLotId(e.target.value)}
              >
                <option value="">Auto-pick oldest cash first (FIFO)</option>
                {activeCashLots.map((lot) => (
                  <option key={lot.id} value={lot.id}>
                    {lot.source} ({formatINR(lot.remaining_rupees)} left)
                  </option>
                ))}
              </select>
            </div>
          )}

          <div className="field">
            <label>What did you spend on?</label>
            <input
              className="input"
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="e.g. Petrol refill, Swiggy dinner"
              required
              autoFocus
            />
          </div>
          <div className="field">
            <label>Amount (₹)</label>
            <input
              className="input tabular"
              type="number"
              inputMode="decimal"
              step="0.01"
              min="1"
              value={amount}
              onChange={(e) => setAmount(e.target.value)}
              placeholder="450"
              required
            />
          </div>
          <div className="field">
            <label>
              {paymentMode === "cash"
                ? "Category Tag (for charts; bank bucket stays untouched)"
                : "Primary Bucket"}
            </label>
            <select
              className="select"
              value={bucketId}
              onChange={(e) => setBucketId(e.target.value)}
            >
              {buckets.map((b) => (
                <option key={b.id} value={b.id}>
                  {b.name} ({formatINR(b.balance_rupees)} left)
                </option>
              ))}
            </select>
          </div>
          <div className="field">
            <label>Merchant (optional)</label>
            <input
              className="input"
              value={merchant}
              onChange={(e) => setMerchant(e.target.value)}
              placeholder="IndianOil / Zomato / Blinkit"
            />
          </div>

          <button type="submit" className="btn btn-primary" style={{ width: "100%", marginTop: 8, padding: "12px 14px" }} disabled={busy}>
            {busy
              ? "Recording..."
              : paymentMode === "cash"
              ? "Deduct From Cash Wallet"
              : "Deduct From Bucket"}
          </button>
        </form>
      </div>
    </div>
  );
}

interface IncomeAndTransferPanelProps {
  buckets: Bucket[];
  isMobile?: boolean;
  onAllocateIncome: (payload: {
    source: string;
    total_rupees: number;
    allocations: { bucket_id: string; amount_rupees: number }[];
  }) => Promise<void>;
  onTransfer: (payload: {
    from_bucket_id: string;
    to_bucket_id: string;
    amount_rupees: number;
    note: string;
  }) => Promise<void>;
}

export function IncomeAndTransferPanel({
  buckets,
  isMobile = false,
  onAllocateIncome,
  onTransfer,
}: IncomeAndTransferPanelProps) {
  const [source, setSource] = useState("Monthly Salary");
  const [total, setTotal] = useState("50000");
  const [allocMap, setAllocMap] = useState<Record<string, string>>({});

  const [fromId, setFromId] = useState("");
  const [toId, setToId] = useState("");
  const [xferAmt, setXferAmt] = useState("");
  const [xferNote, setXferNote] = useState("Mid-month rebalance");

  useEffect(() => {
    if (buckets.length === 0) return;
    setAllocMap((prev) => {
      if (Object.keys(prev).length === buckets.length) return prev;
      return buildSplit(buckets, Number(total) || 50000);
    });
    if (!fromId) setFromId(buckets[0].id);
    if (!toId && buckets.length > 1) setToId(buckets[1].id);
  }, [buckets]);

  function buildSplit(list: Bucket[], amt: number): Record<string, string> {
    const next: Record<string, string> = {};
    let assigned = 0;
    list.forEach((b, idx) => {
      if (idx === list.length - 1) {
        next[b.id] = String(Math.max(0, Math.round((amt - assigned) * 100) / 100));
      } else {
        const piece = Math.round(((amt * b.default_split_pct) / 100) * 100) / 100;
        assigned += piece;
        next[b.id] = String(piece);
      }
    });
    return next;
  }

  const allocSum = buckets.reduce((sum, b) => sum + (Number(allocMap[b.id]) || 0), 0);

  async function submitIncome(e: FormEvent) {
    e.preventDefault();
    await onAllocateIncome({
      source,
      total_rupees: Number(total),
      allocations: buckets.map((b) => ({
        bucket_id: b.id,
        amount_rupees: Number(allocMap[b.id] || 0),
      })),
    });
  }

  async function submitTransfer(e: FormEvent) {
    e.preventDefault();
    await onTransfer({
      from_bucket_id: fromId,
      to_bucket_id: toId,
      amount_rupees: Number(xferAmt),
      note: xferNote,
    });
    setXferAmt("");
  }

  return (
    <div
      style={{
        display: "grid",
        gridTemplateColumns: isMobile ? "1fr" : "1.35fr 1fr",
        gap: 16,
        alignItems: "start",
      }}
    >
      <form onSubmit={submitIncome} className="card animate-in">
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 12, gap: 8 }}>
          <div>
            <h3 style={{ margin: 0, fontSize: 16 }}>Allocate Income</h3>
            <div className="muted" style={{ fontSize: 12 }}>Every rupee must be assigned</div>
          </div>
          <button
            type="button"
            className="btn btn-secondary"
            style={{ padding: "6px 10px", fontSize: 12 }}
            onClick={() => setAllocMap(buildSplit(buckets, Number(total) || 0))}
          >
            <Sparkles size={13} /> Auto-Split %
          </button>
        </div>

        <div style={{ display: "grid", gridTemplateColumns: isMobile ? "1fr" : "1fr 1fr", gap: 10 }}>
          <div className="field">
            <label>Income Source</label>
            <input
              className="input"
              value={source}
              onChange={(e) => setSource(e.target.value)}
              required
            />
          </div>
          <div className="field">
            <label>Total Amount (₹)</label>
            <input
              className="input tabular"
              type="number"
              inputMode="decimal"
              min="1"
              value={total}
              onChange={(e) => setTotal(e.target.value)}
              required
            />
          </div>
        </div>

        <div style={{ marginTop: 4, marginBottom: 14 }}>
          {buckets.map((b) => (
            <div
              key={b.id}
              style={{
                display: "grid",
                gridTemplateColumns: "1fr 124px",
                gap: 10,
                alignItems: "center",
                marginBottom: 8,
              }}
            >
              <span style={{ fontSize: 13 }}>
                <strong>{b.name}</strong>{" "}
                <span className="muted">({b.default_split_pct}%)</span>
              </span>
              <input
                className="input tabular"
                type="number"
                inputMode="decimal"
                min="0"
                step="0.01"
                value={allocMap[b.id] ?? "0"}
                onChange={(e) =>
                  setAllocMap((prev) => ({ ...prev, [b.id]: e.target.value }))
                }
              />
            </div>
          ))}
        </div>

        <div
          style={{
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
            marginBottom: 12,
            fontSize: 13,
          }}
        >
          <span className="muted">Allocated Sum</span>
          <strong
            className="tabular"
            style={{
              color:
                Math.abs(allocSum - (Number(total) || 0)) < 0.01
                  ? "var(--emerald)"
                  : "var(--gold)",
            }}
          >
            {formatINR(allocSum)} / {formatINR(Number(total) || 0)}
          </strong>
        </div>

        <button type="submit" className="btn btn-primary" style={{ width: "100%", padding: "11px 14px" }}>
          Allocate Income to Buckets
        </button>
      </form>

      <form onSubmit={submitTransfer} className="card animate-in">
        <h3 style={{ marginTop: 0, fontSize: 16, display: "flex", alignItems: "center", gap: 8 }}>
          <ArrowLeftRight size={17} color="#f97316" /> Rebalance Buckets
        </h3>
        <div className="muted" style={{ marginBottom: 12, fontSize: 12 }}>
          Move funds cleanly with full audit entries (e.g. Normal Expense → Goal).
        </div>

        <div className="field">
          <label>From Bucket</label>
          <select className="select" value={fromId} onChange={(e) => setFromId(e.target.value)}>
            {buckets.map((b) => (
              <option key={b.id} value={b.id}>
                {b.name} ({formatINR(b.balance_rupees)})
              </option>
            ))}
          </select>
        </div>

        <div className="field">
          <label>To Bucket</label>
          <select className="select" value={toId} onChange={(e) => setToId(e.target.value)}>
            {buckets.map((b) => (
              <option key={b.id} value={b.id}>
                {b.name} ({formatINR(b.balance_rupees)})
              </option>
            ))}
          </select>
        </div>

        <div className="field">
          <label>Amount (₹)</label>
          <input
            className="input tabular"
            type="number"
            inputMode="decimal"
            min="1"
            step="0.01"
            value={xferAmt}
            onChange={(e) => setXferAmt(e.target.value)}
            placeholder="1000"
            required
          />
        </div>

        <div className="field">
          <label>Note</label>
          <input
            className="input"
            value={xferNote}
            onChange={(e) => setXferNote(e.target.value)}
            required
          />
        </div>

        <button type="submit" className="btn btn-secondary" style={{ width: "100%", padding: "11px 14px" }}>
          Transfer Funds
        </button>
      </form>
    </div>
  );
}

interface NewBucketDrawerProps {
  open: boolean;
  defaultKind?: BucketKind;
  isMobile?: boolean;
  onClose: () => void;
  onCreate: (payload: {
    name: string;
    kind: BucketKind;
    low_threshold_pct: number;
    default_split_pct: number;
    is_protected: boolean;
    is_hidden: boolean;
    goal_target_rupees: number | null;
    goal_deadline: string | null;
  }) => Promise<void>;
}

export function NewBucketDrawer({
  open,
  defaultKind = "flexible",
  isMobile = false,
  onClose,
  onCreate,
}: NewBucketDrawerProps) {
  const [name, setName] = useState("");
  const [kind, setKind] = useState<BucketKind>(defaultKind);
  const [splitPct, setSplitPct] = useState("5");
  const [isProtected, setIsProtected] = useState(defaultKind === "goal");
  const [isHidden, setIsHidden] = useState(false);
  const [target, setTarget] = useState("");
  const [deadline, setDeadline] = useState("");

  useEffect(() => {
    if (open) {
      setKind(defaultKind);
      setIsProtected(defaultKind === "goal");
    }
  }, [open, defaultKind]);

  if (!open) return null;

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    await onCreate({
      name,
      kind,
      low_threshold_pct: 20,
      default_split_pct: Number(splitPct) || 0,
      is_protected: isProtected,
      is_hidden: isHidden,
      goal_target_rupees: target ? Number(target) : null,
      goal_deadline: deadline || null,
    });
    setName("");
    setTarget("");
    setDeadline("");
    setIsProtected(false);
    setIsHidden(false);
    onClose();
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
          <h2 style={{ margin: 0, fontSize: 18 }}>
            {kind === "goal" ? "Create New Goal" : "Create Custom Bucket"}
          </h2>
          <button className="btn btn-secondary" onClick={onClose}>
            <X size={15} />
          </button>
        </div>

        <form onSubmit={handleSubmit}>
          <div className="field">
            <label>Name</label>
            <input
              className="input"
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder={kind === "goal" ? "e.g. Bike Fund, Bali Trip" : "e.g. Emergency Buffer"}
              required
            />
          </div>
          <div className="field">
            <label>Category Type</label>
            <select
              className="select"
              value={kind}
              onChange={(e) => setKind(e.target.value as BucketKind)}
            >
              <option value="flexible">Flexible Spending</option>
              <option value="fixed_obligation">Fixed Obligation</option>
              <option value="investment">Investment / Savings</option>
              <option value="goal">Long-Term Goal</option>
            </select>
          </div>
          <div className="field">
            <label>Default Income Split %</label>
            <input
              className="input tabular"
              type="number"
              min="0"
              max="100"
              value={splitPct}
              onChange={(e) => setSplitPct(e.target.value)}
            />
          </div>
          <div className="field">
            <label>Goal Target (₹, optional)</label>
            <input
              className="input tabular"
              type="number"
              min="1"
              value={target}
              onChange={(e) => setTarget(e.target.value)}
              placeholder="50000"
              required={kind === "goal"}
            />
          </div>
          <div className="field">
            <label>Goal Deadline (optional)</label>
            <input
              className="input"
              type="date"
              value={deadline}
              onChange={(e) => setDeadline(e.target.value)}
            />
          </div>
          <label style={{ display: "flex", alignItems: "center", gap: 8, fontSize: 13, marginBottom: 10 }}>
            <input
              type="checkbox"
              checked={isProtected}
              onChange={(e) => setIsProtected(e.target.checked)}
            />
            Protected bucket (avoid suggesting for casual expense overflow)
          </label>
          <label style={{ display: "flex", alignItems: "center", gap: 8, fontSize: 13, marginBottom: 16 }}>
            <input
              type="checkbox"
              checked={isHidden}
              onChange={(e) => setIsHidden(e.target.checked)}
            />
            Hide from default view (private goal)
          </label>
          <button type="submit" className="btn btn-primary" style={{ width: "100%", padding: "12px 14px" }}>
            {kind === "goal" ? "Create Goal" : "Create Bucket"}
          </button>
        </form>
      </div>
    </div>
  );
}

interface EditBucketDrawerProps {
  bucket: Bucket | null;
  allBuckets: Bucket[];
  isMobile?: boolean;
  onClose: () => void;
  onSave: (
    bucketId: string,
    payload: {
      name: string;
      default_split_pct: number;
      is_protected: boolean;
      is_hidden: boolean;
      goal_target_rupees?: number | null;
      goal_deadline?: string | null;
    }
  ) => Promise<void>;
  onDelete: (bucketId: string, transferToBucketId?: string) => Promise<void>;
}

export function EditBucketDrawer({
  bucket,
  allBuckets,
  isMobile = false,
  onClose,
  onSave,
  onDelete,
}: EditBucketDrawerProps) {
  const [name, setName] = useState("");
  const [splitPct, setSplitPct] = useState("0");
  const [isProtected, setIsProtected] = useState(false);
  const [isHidden, setIsHidden] = useState(false);
  const [target, setTarget] = useState("");
  const [deadline, setDeadline] = useState("");
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [transferToId, setTransferToId] = useState("");

  const otherBuckets = allBuckets.filter((b) => b.id !== bucket?.id);

  useEffect(() => {
    if (!bucket) return;
    setName(bucket.name);
    setSplitPct(String(bucket.default_split_pct));
    setIsProtected(bucket.is_protected);
    setIsHidden(bucket.is_hidden);
    setTarget(bucket.goal_target_rupees ? String(bucket.goal_target_rupees) : "");
    setDeadline(bucket.goal_deadline ?? "");
    setConfirmDelete(false);
    setTransferToId(allBuckets.find((b) => b.id !== bucket.id)?.id ?? "");
  }, [bucket, allBuckets]);

  if (!bucket) return null;

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    if (!bucket) return;
    await onSave(bucket.id, {
      name,
      default_split_pct: Number(splitPct) || 0,
      is_protected: isProtected,
      is_hidden: isHidden,
      goal_target_rupees: target ? Number(target) : undefined,
      goal_deadline: deadline || undefined,
    });
    onClose();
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
          <h2 style={{ margin: 0, fontSize: 18 }}>Edit {bucket.name}</h2>
          <button className="btn btn-secondary" onClick={onClose}>
            <X size={15} />
          </button>
        </div>

        <form onSubmit={handleSubmit}>
          <div className="field">
            <label>Name</label>
            <input
              className="input"
              value={name}
              onChange={(e) => setName(e.target.value)}
              required
            />
          </div>
          <div className="field">
            <label>Default Income Split %</label>
            <input
              className="input tabular"
              type="number"
              min="0"
              max="100"
              value={splitPct}
              onChange={(e) => setSplitPct(e.target.value)}
            />
          </div>
          <div className="field">
            <label>Goal Target (₹, optional)</label>
            <input
              className="input tabular"
              type="number"
              min="1"
              value={target}
              onChange={(e) => setTarget(e.target.value)}
            />
          </div>
          <div className="field">
            <label>Goal Deadline (optional)</label>
            <input
              className="input"
              type="date"
              value={deadline}
              onChange={(e) => setDeadline(e.target.value)}
            />
          </div>
          <label style={{ display: "flex", alignItems: "center", gap: 8, fontSize: 13, marginBottom: 10 }}>
            <input
              type="checkbox"
              checked={isProtected}
              onChange={(e) => setIsProtected(e.target.checked)}
            />
            Protected bucket
          </label>
          <label style={{ display: "flex", alignItems: "center", gap: 8, fontSize: 13, marginBottom: 16 }}>
            <input
              type="checkbox"
              checked={isHidden}
              onChange={(e) => setIsHidden(e.target.checked)}
            />
            Hide from default view
          </label>
          <button type="submit" className="btn btn-primary" style={{ width: "100%", padding: "12px 14px" }}>
            Save Changes
          </button>
        </form>

        <div
          style={{
            marginTop: 18,
            paddingTop: 14,
            borderTop: "1px solid var(--border-subtle)",
          }}
        >
          {!confirmDelete ? (
            <button
              type="button"
              className="btn btn-danger"
              style={{ width: "100%", padding: "10px 12px" }}
              onClick={() => setConfirmDelete(true)}
            >
              <Trash2 size={14} /> Delete / Archive {bucket.kind === "goal" ? "Goal" : "Bucket"}
            </button>
          ) : (
            <div
              style={{
                background: "#fff1f2",
                border: "1px solid #fecdd3",
                borderRadius: 12,
                padding: 12,
              }}
            >
              <div style={{ fontSize: 12.5, fontWeight: 700, color: "#9f1239", marginBottom: 6 }}>
                Confirm removal of “{bucket.name}”
              </div>
              {bucket.balance_rupees > 0 ? (
                <div className="field" style={{ marginBottom: 10 }}>
                  <label style={{ color: "#881337" }}>
                    Move remaining {formatINR(bucket.balance_rupees)} to:
                  </label>
                  <select
                    className="select"
                    value={transferToId}
                    onChange={(e) => setTransferToId(e.target.value)}
                  >
                    {otherBuckets.map((b) => (
                      <option key={b.id} value={b.id}>
                        {b.name} ({formatINR(b.balance_rupees)})
                      </option>
                    ))}
                  </select>
                </div>
              ) : (
                <div style={{ fontSize: 12, color: "#881337", marginBottom: 10 }}>
                  Unused buckets are deleted; buckets with past history are archived safely.
                </div>
              )}
              <div style={{ display: "flex", gap: 8 }}>
                <button
                  type="button"
                  className="btn btn-danger"
                  style={{ flex: 1 }}
                  disabled={bucket.balance_rupees > 0 && !transferToId}
                  onClick={async () => {
                    await onDelete(
                      bucket.id,
                      bucket.balance_rupees > 0 ? transferToId : undefined
                    );
                    onClose();
                  }}
                >
                  Confirm Delete
                </button>
                <button
                  type="button"
                  className="btn btn-secondary"
                  onClick={() => setConfirmDelete(false)}
                >
                  Cancel
                </button>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
