export type BucketKind = "fixed_obligation" | "flexible" | "investment" | "goal";
export type WarningLevel = "NONE" | "LOW" | "EMPTY";
export type ExpenseStatus = "committed" | "awaiting_fallback" | "cancelled" | "reversed";
export type LedgerEntryType =
  | "allocation"
  | "debit"
  | "fallback_debit"
  | "transfer_out"
  | "transfer_in"
  | "reversal";

export interface Bucket {
  id: string;
  name: string;
  slug: string;
  kind: BucketKind;
  allocated_rupees: number;
  balance_rupees: number;
  spent_rupees: number;
  remaining_pct: number;
  warning_level: WarningLevel;
  low_threshold_pct: number;
  default_split_pct: number;
  is_protected: boolean;
  is_hidden: boolean;
  goal_target_rupees: number | null;
  goal_progress_pct: number | null;
  goal_deadline: string | null;
}

export interface BucketWarning {
  bucket_id: string;
  bucket_name: string;
  warning_level: WarningLevel;
  remaining_rupees: number;
  remaining_pct: number;
  message: string;
}

export interface FallbackOption {
  bucket_id: string;
  bucket_name: string;
  kind: BucketKind;
  available_rupees: number;
  can_cover_full: boolean;
  is_protected: boolean;
  suggested_deduct_rupees: number;
}

export interface Expense {
  id: string;
  description: string;
  merchant: string | null;
  category_hint: string | null;
  amount_rupees: number;
  primary_bucket_id: string;
  primary_bucket_name: string;
  payment_mode?: "bucket" | "cash";
  cash_source_label?: string | null;
  status: ExpenseStatus;
  incurred_at: string;
  created_at: string;
}

export interface LedgerEntry {
  id: string;
  bucket_id: string;
  bucket_name: string;
  entry_type: LedgerEntryType;
  delta_rupees: number;
  balance_after_rupees: number;
  note: string;
  created_at: string;
}

export interface PendingOverflow {
  pending_overflow_id: string;
  expense_id: string;
  description: string;
  amount_rupees: number;
  primary_bucket_id: string;
  primary_bucket_name: string;
  primary_available_rupees: number;
  shortfall_rupees: number;
  suggested_fallbacks: FallbackOption[];
  created_at: string;
}

export interface CashUsageItem {
  entry_id: string;
  expense_id: string | null;
  description: string;
  category_name: string | null;
  amount_rupees: number;
  balance_after_rupees: number;
  status: string;
  created_at: string;
}

export interface CashLot {
  id: string;
  source: string;
  purpose: string | null;
  initial_rupees: number;
  remaining_rupees: number;
  spent_rupees: number;
  remaining_pct: number;
  created_at: string;
  usages: CashUsageItem[];
}

export interface DashboardSummary {
  total_allocated_rupees: number;
  total_balance_rupees: number;
  total_spent_rupees: number;
  total_cash_rupees: number;
  buckets: Bucket[];
  cash_lots: CashLot[];
  pending_overflows: PendingOverflow[];
  recent_expenses: Expense[];
}

export interface DailySpendPoint {
  date: string;
  label: string;
  spent_rupees: number;
  expense_count: number;
  is_weekend: boolean;
}

export interface BucketSpend {
  bucket_id: string;
  bucket_name: string;
  spent_rupees: number;
  allocated_rupees: number;
  share_pct: number;
}

export interface DashboardAnalytics {
  days: number;
  total_period_spent_rupees: number;
  avg_daily_spend_rupees: number;
  today_spent_rupees: number;
  peak_day_label: string | null;
  peak_day_rupees: number;
  daily_series: DailySpendPoint[];
  bucket_spend: BucketSpend[];
}

export interface ExpenseCreateResponse {
  status: "COMMITTED" | "NEEDS_FALLBACK";
  expense: Expense;
  message: string;
  warnings: BucketWarning[];
  pending_overflow_id?: string | null;
  primary_available_rupees?: number | null;
  shortfall_rupees?: number | null;
  suggested_fallbacks: FallbackOption[];
}

export interface ToolCallTrace {
  agent_name: string;
  tool_name: string;
  arguments: Record<string, unknown>;
  result_summary: string;
  duration_ms: number;
}

export interface AgentChatResponse {
  reply: string;
  transcript?: string | null;
  intent:
    | "log_expense"
    | "allocate_income"
    | "receive_cash"
    | "resolve_overflow"
    | "revert_expense"
    | "coaching_advice"
    | "query_status"
    | "general_help";
  mode_used: "mock" | "gemini";
  action_status: "INFO" | "COMMITTED" | "NEEDS_FALLBACK" | "CANCELLED" | "REVERSED";
  warnings: BucketWarning[];
  pending_overflow: PendingOverflow | null;
  reversible_expense_id?: string | null;
  tool_traces: ToolCallTrace[];
  ledger_changed: boolean;
}

export interface AgentStatus {
  configured_mode: string;
  effective_mode: "mock" | "gemini";
  model: string;
  voice_capable?: boolean;
  agents: string[];
  tools: string[];
}

export interface MerchantLeak {
  merchant_or_item: string;
  tx_count: number;
  total_spent_rupees: number;
  avg_ticket_rupees: number;
  primary_category: string;
}

export interface BucketRunway {
  bucket_id: string;
  bucket_name: string;
  balance_rupees: number;
  daily_burn_rupees: number;
  estimated_days_left: number | null;
  status: "HEALTHY" | "WATCH" | "CRITICAL";
}

export interface GoalPace {
  bucket_id: string;
  goal_name: string;
  saved_rupees: number;
  target_rupees: number;
  progress_pct: number;
  months_left: number | null;
  required_monthly_rupees: number | null;
  status: "ON_TRACK" | "BEHIND" | "ACHIEVED" | "NO_DEADLINE";
}

export interface CoachingTip {
  severity: "alert" | "tip" | "win";
  title: string;
  detail: string;
  potential_monthly_savings_rupees: number | null;
}

export interface MemoryMatch {
  id: string;
  memory_type: string;
  content: string;
  similarity: number;
  metadata: Record<string, unknown>;
}

export interface CoachingReport {
  headline: string;
  period_days: number;
  total_spent_rupees: number;
  weekday_avg_rupees: number;
  weekend_avg_rupees: number;
  weekend_spike_ratio: number;
  merchant_leaks: MerchantLeak[];
  bucket_runways: BucketRunway[];
  goal_paces: GoalPace[];
  recommendations: CoachingTip[];
  memory_count: number;
}

export interface AuthUser {
  id: string;
  email: string;
  full_name: string;
}

export interface AuthResponse {
  access_token: string;
  token_type: string;
  user: AuthUser;
}

export interface ReminderStatus {
  enabled: boolean;
  reminder_time_hhmm: string;
  timezone_name: string;
  today_date: string;
  expenses_logged_today: number;
  due_now: boolean;
  checked_in_today: boolean;
  message: string;
}
