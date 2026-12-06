from collections import defaultdict
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.money import format_inr, paise_to_rupees
from app.memory import pattern_store
from app.models.ledger import Bucket, BucketKind, Expense, ExpenseStatus
from app.schemas.insights import (
    BucketRunwayOut,
    CoachingReportOut,
    CoachingTipOut,
    GoalPaceOut,
    MerchantLeakOut,
)


def _normalize_merchant_key(exp: Expense) -> str:
    if exp.merchant and exp.merchant.strip():
        return exp.merchant.strip().title()
    words = [w for w in exp.description.strip().split() if len(w) > 2]
    return " ".join(words[:2]).title() if words else exp.description.strip().title()


def build_coaching_report(
    db: Session, user_id: str, period_days: int = 30
) -> CoachingReportOut:
    """Compute exact behavioral spending patterns, runway risks, and goal pace checks."""
    now = datetime.now(timezone.utc)
    start_dt = now - timedelta(days=period_days)

    buckets = list(
        db.scalars(
            select(Bucket)
            .where(Bucket.user_id == user_id, Bucket.is_archived == False)  # noqa: E712
            .order_by(Bucket.created_at)
        ).all()
    )
    bucket_map = {b.id: b for b in buckets}

    committed = list(
        db.scalars(
            select(Expense).where(
                Expense.user_id == user_id,
                Expense.status == ExpenseStatus.COMMITTED,
                Expense.incurred_at >= start_dt,
            )
        ).all()
    )

    # Ensure every committed expense is indexed in semantic memory
    for exp in committed:
        b = bucket_map.get(exp.primary_bucket_id)
        if b:
            pattern_store.index_expense_memory(db, exp, b.name, user_id=user_id)

    total_paise = sum(e.amount_paise for e in committed)

    # 1. Weekday vs Weekend spend rate
    weekday_totals: dict = defaultdict(int)
    weekend_totals: dict = defaultdict(int)
    for exp in committed:
        d = exp.incurred_at.date()
        if d.weekday() >= 5:
            weekend_totals[d] += exp.amount_paise
        else:
            weekday_totals[d] += exp.amount_paise

    weekday_avg_paise = (
        sum(weekday_totals.values()) // len(weekday_totals) if weekday_totals else 0
    )
    weekend_avg_paise = (
        sum(weekend_totals.values()) // len(weekend_totals) if weekend_totals else 0
    )
    spike_ratio = (
        round(weekend_avg_paise / weekday_avg_paise, 2)
        if weekday_avg_paise > 0 and weekend_avg_paise > 0
        else 1.0
    )

    # 2. Recurring merchant / micro-spend leaks
    merchant_groups: dict[str, list[Expense]] = defaultdict(list)
    for exp in committed:
        merchant_groups[_normalize_merchant_key(exp)].append(exp)

    leaks: list[MerchantLeakOut] = []
    for key, exps in merchant_groups.items():
        if len(exps) >= 2:
            m_paise = sum(e.amount_paise for e in exps)
            avg_paise = m_paise // len(exps)
            top_bucket_id = max(
                {e.primary_bucket_id for e in exps},
                key=lambda bid: sum(1 for e in exps if e.primary_bucket_id == bid),
            )
            leaks.append(
                MerchantLeakOut(
                    merchant_or_item=key,
                    tx_count=len(exps),
                    total_spent_rupees=paise_to_rupees(m_paise),
                    avg_ticket_rupees=paise_to_rupees(avg_paise),
                    primary_category=bucket_map[top_bucket_id].name
                    if top_bucket_id in bucket_map
                    else "General",
                )
            )
    leaks.sort(key=lambda x: -x.total_spent_rupees)
    leaks = leaks[:5]

    # 3. Flexible bucket runway & burn velocity (only bank/UPI bucket debits)
    bucket_spend_paise: dict[str, int] = defaultdict(int)
    for exp in committed:
        if exp.payment_mode != "cash":
            bucket_spend_paise[exp.primary_bucket_id] += exp.amount_paise

    runways: list[BucketRunwayOut] = []
    for b in buckets:
        if b.is_hidden or b.kind != BucketKind.FLEXIBLE:
            continue
        spent_p = bucket_spend_paise.get(b.id, 0)
        created_dt = (
            b.created_at
            if b.created_at.tzinfo is not None
            else b.created_at.replace(tzinfo=timezone.utc)
        )
        active_days = max(1, min(period_days, (now - created_dt).days + 1))
        daily_burn_p = spent_p // active_days if spent_p > 0 else 0
        est_days = (
            b.balance_paise // daily_burn_p
            if daily_burn_p > 0 and b.balance_paise > 0
            else (0 if b.balance_paise <= 0 and b.allocated_paise > 0 else None)
        )
        status = (
            "CRITICAL"
            if (est_days is not None and est_days <= 5)
            else "WATCH"
            if (est_days is not None and est_days <= 12)
            else "HEALTHY"
        )
        runways.append(
            BucketRunwayOut(
                bucket_id=b.id,
                bucket_name=b.name,
                balance_rupees=paise_to_rupees(b.balance_paise),
                daily_burn_rupees=paise_to_rupees(daily_burn_p),
                estimated_days_left=est_days,
                status=status,
            )
        )

    # 4. Goal pace audit (Ring for GF & any custom goals)
    goal_paces: list[GoalPaceOut] = []
    today = now.date()
    for b in buckets:
        if b.is_hidden or (b.kind != BucketKind.GOAL and b.goal_target_paise is None):
            continue
        target_p = b.goal_target_paise or 0
        rem_p = max(0, target_p - b.balance_paise)
        progress = (
            round(min(100.0, (b.balance_paise / target_p) * 100.0), 1)
            if target_p > 0
            else 0.0
        )
        months_left = None
        req_monthly = None
        if rem_p == 0 and target_p > 0:
            g_status = "ACHIEVED"
        elif b.goal_deadline:
            days_left = max(1, (b.goal_deadline - today).days)
            months_left = max(1, (days_left + 29) // 30)
            req_monthly = paise_to_rupees((rem_p + months_left - 1) // months_left)
            g_status = "ON_TRACK" if progress >= 5.0 or b.default_split_pct >= 10 else "BEHIND"
        else:
            g_status = "NO_DEADLINE"

        goal_paces.append(
            GoalPaceOut(
                bucket_id=b.id,
                goal_name=b.name,
                saved_rupees=paise_to_rupees(b.balance_paise),
                target_rupees=paise_to_rupees(target_p),
                progress_pct=progress,
                months_left=months_left,
                required_monthly_rupees=req_monthly,
                status=g_status,  # type: ignore[arg-type]
            )
        )

    # 5. Concrete Coaching Recommendations
    recommendations: list[CoachingTipOut] = []

    if spike_ratio >= 1.35 and weekend_avg_paise > 0:
        excess_per_weekend_day = max(0, weekend_avg_paise - weekday_avg_paise)
        est_monthly_save = paise_to_rupees(excess_per_weekend_day * 4)
        recommendations.append(
            CoachingTipOut(
                severity="alert",
                title=f"Weekend spending is {spike_ratio}x higher than weekdays",
                detail=(
                    f"You average {format_inr(weekend_avg_paise)}/day on weekends vs. "
                    f"{format_inr(weekday_avg_paise)}/day on weekdays. Capping weekend outings "
                    "saves extra cash for your goals."
                ),
                potential_monthly_savings_rupees=est_monthly_save,
            )
        )

    if leaks:
        top_leak = leaks[0]
        trim_rupees = round(top_leak.total_spent_rupees * 0.25, 2)
        recommendations.append(
            CoachingTipOut(
                severity="tip",
                title=f"Frequent spend pattern: {top_leak.merchant_or_item} ({top_leak.tx_count}x)",
                detail=(
                    f"You spent {format_inr(int(round(top_leak.total_spent_rupees * 100)))} across "
                    f"{top_leak.tx_count} transactions on {top_leak.merchant_or_item} ({top_leak.primary_category}). "
                    f"Trimming 25% frees ~{format_inr(int(round(trim_rupees * 100)))}."
                ),
                potential_monthly_savings_rupees=trim_rupees,
            )
        )

    for rw in runways:
        if rw.status in ("CRITICAL", "WATCH") and rw.estimated_days_left is not None:
            recommendations.append(
                CoachingTipOut(
                    severity="alert" if rw.status == "CRITICAL" else "tip",
                    title=f"{rw.bucket_name} runway: ~{rw.estimated_days_left} days left",
                    detail=(
                        f"At your current pace of {format_inr(int(round(rw.daily_burn_rupees * 100)))}/day, "
                        f"{rw.bucket_name} ({format_inr(int(round(rw.balance_rupees * 100)))}) may run dry soon."
                    ),
                )
            )

    for gp in goal_paces:
        if gp.status == "BEHIND" and gp.required_monthly_rupees:
            recommendations.append(
                CoachingTipOut(
                    severity="tip",
                    title=f"Pace check for {gp.goal_name}",
                    detail=(
                        f"To hit {format_inr(int(round(gp.target_rupees * 100)))} in {gp.months_left} months, "
                        f"aim for {format_inr(int(round(gp.required_monthly_rupees * 100)))}/month."
                    ),
                )
            )
        elif gp.status == "ACHIEVED":
            recommendations.append(
                CoachingTipOut(
                    severity="win",
                    title=f"Goal reached: {gp.goal_name}!",
                    detail="Target met — consider shifting future allocations to Mutual Funds or a new goal.",
                )
            )

    if not recommendations:
        if committed:
            recommendations.append(
                CoachingTipOut(
                    severity="win",
                    title="Steady spending discipline",
                    detail=(
                        f"Logged {len(committed)} transactions totaling {format_inr(total_paise)} "
                        "with no major weekend spikes or runway alerts."
                    ),
                )
            )
        else:
            recommendations.append(
                CoachingTipOut(
                    severity="tip",
                    title="Start logging daily to unlock pattern coaching",
                    detail=(
                        "Log expenses over the next 3–7 days via JARVIS Voice or quick log so I can "
                        "spot weekend spikes, merchant leaks, and goal pace gaps."
                    ),
                )
            )

    for tip in recommendations[:2]:
        if tip.severity in ("alert", "tip") and committed:
            pattern_store.save_insight_memory(
                db, tip.title, tip.detail, {"severity": tip.severity}, user_id=user_id
            )

    headline = (
        recommendations[0].title
        if recommendations
        else "Spending patterns look balanced."
    )

    return CoachingReportOut(
        headline=headline,
        period_days=period_days,
        total_spent_rupees=paise_to_rupees(total_paise),
        weekday_avg_rupees=paise_to_rupees(weekday_avg_paise),
        weekend_avg_rupees=paise_to_rupees(weekend_avg_paise),
        weekend_spike_ratio=spike_ratio,
        merchant_leaks=leaks,
        bucket_runways=runways,
        goal_paces=goal_paces,
        recommendations=recommendations,
        memory_count=pattern_store.count_memories(db, user_id=user_id),
    )
