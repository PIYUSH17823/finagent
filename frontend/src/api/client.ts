import type {
  AgentChatResponse,
  AgentStatus,
  Bucket,
  BucketKind,
  CashLot,
  CoachingReport,
  DashboardAnalytics,
  DashboardSummary,
  ExpenseCreateResponse,
  LedgerEntry,
  MemoryMatch,
  ReminderStatus,
} from "../types/finance";

const API_HOST =
  (import.meta.env.VITE_API_BASE_URL as string | undefined)?.replace(/\/$/, "") ?? "";
const API_BASE = `${API_HOST}/api/v1`;

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: { "Content-Type": "application/json", ...(options?.headers ?? {}) },
    ...options,
  });
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(body.detail ?? `Request failed (${res.status})`);
  }
  return res.json() as Promise<T>;
}

export const api = {
  getSummary: () => request<DashboardSummary>("/dashboard/summary"),

  getAnalytics: (days = 14) =>
    request<DashboardAnalytics>(`/dashboard/analytics?days=${days}`),

  getLedger: (limit = 50) =>
    request<LedgerEntry[]>(`/dashboard/ledger?limit=${limit}`),

  createBucket: (payload: {
    name: string;
    kind: BucketKind;
    low_threshold_pct: number;
    default_split_pct: number;
    is_protected: boolean;
    is_hidden?: boolean;
    goal_target_rupees?: number | null;
    goal_deadline?: string | null;
  }) =>
    request<Bucket>("/buckets", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  updateBucket: (
    bucketId: string,
    payload: {
      name?: string;
      is_protected?: boolean;
      is_hidden?: boolean;
      default_split_pct?: number;
      goal_target_rupees?: number | null;
      goal_deadline?: string | null;
    }
  ) =>
    request<Bucket>(`/buckets/${bucketId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),

  transferBetweenBuckets: (payload: {
    from_bucket_id: string;
    to_bucket_id: string;
    amount_rupees: number;
    note: string;
  }) =>
    request<Bucket[]>("/buckets/transfer", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  allocateIncome: (payload: {
    source: string;
    total_rupees: number;
    notes?: string;
    allocations: { bucket_id: string; amount_rupees: number }[];
  }) =>
    request<{ message: string; buckets: Bucket[] }>("/income/allocate", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  recordExpense: (payload: {
    description: string;
    amount_rupees: number;
    bucket_id: string;
    merchant?: string;
    category_hint?: string;
    payment_mode?: "bucket" | "cash";
    cash_lot_id?: string | null;
  }) =>
    request<ExpenseCreateResponse>("/expenses", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  receiveCash: (payload: {
    source: string;
    amount_rupees: number;
    purpose?: string;
  }) =>
    request<CashLot>("/cash/receive", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  resolveOverflow: (
    pendingId: string,
    payload: {
      action: "deduct_split" | "cancel";
      fallback_allocations: { bucket_id: string; amount_rupees: number }[];
    }
  ) =>
    request<{ status: string; message: string; buckets: Bucket[] }>(
      `/expenses/pending-overflows/${pendingId}/resolve`,
      {
        method: "POST",
        body: JSON.stringify(payload),
      }
    ),

  revertExpense: (expenseId: string) =>
    request<{ status: string; message: string; buckets: Bucket[] }>(
      `/expenses/${expenseId}/revert`,
      { method: "POST" }
    ),

  getAgentStatus: () => request<AgentStatus>("/agent/status"),

  chatWithAgent: (message: string, pendingOverflowId?: string) =>
    request<AgentChatResponse>("/agent/chat", {
      method: "POST",
      body: JSON.stringify({
        message,
        pending_overflow_id: pendingOverflowId ?? null,
      }),
    }),

  sendVoiceToAgent: async (
    audioBlob: Blob,
    pendingOverflowId?: string,
    fallbackTranscript?: string
  ): Promise<AgentChatResponse> => {
    const formData = new FormData();
    formData.append("file", audioBlob, "voice.webm");
    if (pendingOverflowId) {
      formData.append("pending_overflow_id", pendingOverflowId);
    }
    if (fallbackTranscript) {
      formData.append("fallback_transcript", fallbackTranscript);
    }
    const res = await fetch(`${API_BASE}/agent/voice`, {
      method: "POST",
      body: formData,
    });
    if (!res.ok) {
      const body = await res.json().catch(() => ({}));
      throw new Error(body.detail ?? `Voice upload failed (${res.status})`);
    }
    return res.json() as Promise<AgentChatResponse>;
  },

  getInsights: (days = 30) => request<CoachingReport>(`/insights?days=${days}`),

  searchMemory: (query: string, limit = 5) =>
    request<MemoryMatch[]>(
      `/insights/memory?q=${encodeURIComponent(query)}&limit=${limit}`
    ),

  getReminderStatus: () => request<ReminderStatus>("/reminders/status"),

  updateReminderPreferences: (payload: {
    enabled?: boolean;
    reminder_time_hhmm?: string;
    timezone_name?: string;
  }) =>
    request<ReminderStatus>("/reminders/preferences", {
      method: "PUT",
      body: JSON.stringify(payload),
    }),

  dismissReminder: () =>
    request<ReminderStatus>("/reminders/dismiss", {
      method: "POST",
    }),
};
