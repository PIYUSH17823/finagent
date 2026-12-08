from datetime import date, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.money import rupees_to_paise
from app.models.ledger import Bucket, BucketKind


DEFAULT_BUCKETS = [
    {
        "name": "Parents",
        "slug": "parents",
        "kind": BucketKind.FIXED_OBLIGATION,
        "low_threshold_pct": 15,
        "default_split_pct": 20.0,
        "is_protected": True,
        "goal_target_paise": None,
        "goal_days": None,
    },
    {
        "name": "Normal Expense",
        "slug": "normal-expense",
        "kind": BucketKind.FLEXIBLE,
        "low_threshold_pct": 20,
        "default_split_pct": 35.0,
        "is_protected": False,
        "goal_target_paise": None,
        "goal_days": None,
    },
    {
        "name": "Fuel",
        "slug": "fuel",
        "kind": BucketKind.FLEXIBLE,
        "low_threshold_pct": 20,
        "default_split_pct": 10.0,
        "is_protected": False,
        "goal_target_paise": None,
        "goal_days": None,
    },
    {
        "name": "Savings",
        "slug": "savings",
        "kind": BucketKind.INVESTMENT,
        "low_threshold_pct": 20,
        "default_split_pct": 20.0,
        "is_protected": False,
        "goal_target_paise": None,
        "goal_days": None,
    },
    {
        "name": "Mutual Funds",
        "slug": "mutual-funds",
        "kind": BucketKind.INVESTMENT,
        "low_threshold_pct": 10,
        "default_split_pct": 15.0,
        "is_protected": True,
        "goal_target_paise": None,
        "goal_days": None,
    },
]

SAMPLE_GOAL_BUCKET = {
    "name": "Ring for GF",
    "slug": "ring-for-gf",
    "kind": BucketKind.GOAL,
    "low_threshold_pct": 10,
    "default_split_pct": 15.0,
    "is_protected": True,
    "goal_target_paise": rupees_to_paise(100000),
    "goal_days": 365,
}


def seed_default_buckets(
    db: Session, user_id: str, include_sample_goal: bool = False
) -> list[Bucket]:
    """Create generic starter allocation buckets once for a user if they have none."""
    count = db.scalar(select(func.count(Bucket.id)).where(Bucket.user_id == user_id))
    if count and count > 0:
        return list(
            db.scalars(
                select(Bucket)
                .where(Bucket.user_id == user_id, Bucket.is_archived == False)  # noqa: E712
                .order_by(Bucket.created_at)
            ).all()
        )

    templates = [dict(item) for item in DEFAULT_BUCKETS]
    if include_sample_goal:
        # Keep total default_split_pct = 100% when the sample 15% goal is included for tests
        for item in templates:
            if item["slug"] == "normal-expense":
                item["default_split_pct"] = 25.0
            elif item["slug"] == "savings":
                item["default_split_pct"] = 15.0
        templates.append(dict(SAMPLE_GOAL_BUCKET))

    today = date.today()
    created: list[Bucket] = []
    for item in templates:
        goal_deadline = (
            today + timedelta(days=item["goal_days"])
            if item["goal_days"] is not None
            else None
        )
        bucket = Bucket(
            user_id=user_id,
            name=item["name"],
            slug=item["slug"],
            kind=item["kind"],
            low_threshold_pct=item["low_threshold_pct"],
            default_split_pct=item["default_split_pct"],
            is_protected=item["is_protected"],
            goal_target_paise=item["goal_target_paise"],
            goal_deadline=goal_deadline,
        )
        db.add(bucket)
        created.append(bucket)

    db.commit()
    for bucket in created:
        db.refresh(bucket)
    return created
