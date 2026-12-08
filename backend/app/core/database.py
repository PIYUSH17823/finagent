from collections.abc import Generator

from sqlalchemy import Engine, create_engine, inspect, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import get_settings


class Base(DeclarativeBase):
    """Base declarative class for all SQLAlchemy ORM models."""


def _build_engine(database_url: str) -> Engine:
    # Normalize postgres:// to postgresql+psycopg2:// for Render/Supabase/GCP compatibility
    if database_url.startswith("postgres://"):
        database_url = database_url.replace("postgres://", "postgresql+psycopg2://", 1)
    elif database_url.startswith("postgresql://") and "+" not in database_url.split("://", 1)[0]:
        database_url = database_url.replace("postgresql://", "postgresql+psycopg2://", 1)

    connect_args = {}
    kwargs: dict = {"echo": False, "future": True}
    if database_url.startswith("sqlite"):
        connect_args["check_same_thread"] = False
    else:
        kwargs["pool_pre_ping"] = True
        kwargs["pool_recycle"] = 300

    return create_engine(database_url, connect_args=connect_args, **kwargs)


settings = get_settings()
engine = _build_engine(settings.database_url)
SessionLocal = sessionmaker(
    bind=engine,
    class_=Session,
    expire_on_commit=False,
    autoflush=False,
)


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a SQLAlchemy database session."""
    with SessionLocal() as session:
        yield session


def init_db() -> None:
    """Create database tables if they do not yet exist and apply lightweight additive columns."""
    from app.models import ledger, memory, reminder, user  # noqa: F401

    Base.metadata.create_all(bind=engine)
    inspector = inspect(engine)
    tables = set(inspector.get_table_names())
    is_postgres = engine.dialect.name == "postgresql"

    tenant_tables = [
        "buckets",
        "income_events",
        "expenses",
        "cash_lots",
        "cash_ledger_entries",
        "ledger_entries",
        "pending_overflows",
        "pattern_memories",
        "reminder_preferences",
        "check_in_logs",
    ]

    with engine.begin() as conn:
        if "buckets" in tables:
            cols = {c["name"] for c in inspector.get_columns("buckets")}
            if "is_hidden" not in cols:
                conn.execute(
                    text("ALTER TABLE buckets ADD COLUMN is_hidden BOOLEAN NOT NULL DEFAULT false")
                )
            if "is_archived" not in cols:
                conn.execute(
                    text("ALTER TABLE buckets ADD COLUMN is_archived BOOLEAN NOT NULL DEFAULT false")
                )
            if is_postgres:
                conn.execute(text("ALTER TABLE buckets DROP CONSTRAINT IF EXISTS buckets_name_key"))
                conn.execute(text("ALTER TABLE buckets DROP CONSTRAINT IF EXISTS buckets_slug_key"))
                conn.execute(text("DROP INDEX IF EXISTS ix_buckets_slug"))
                conn.execute(text("DROP INDEX IF EXISTS ix_buckets_name"))
            else:
                # SQLite cannot DROP inline UNIQUE(name) constraints; rebuild buckets table if legacy DDL is present
                ddl = conn.execute(
                    text("SELECT sql FROM sqlite_master WHERE type='table' AND name='buckets'")
                ).scalar()
                has_legacy_unique = bool(
                    ddl and "UNIQUE (name)" in ddl and "uq_bucket_user_name" not in ddl
                )
                if has_legacy_unique:
                    conn.execute(text("PRAGMA foreign_keys=OFF"))
                    conn.execute(
                        text(
                            """
                            CREATE TABLE buckets_migrated (
                                id VARCHAR(36) NOT NULL PRIMARY KEY,
                                user_id VARCHAR(36),
                                name VARCHAR(100) NOT NULL,
                                slug VARCHAR(100) NOT NULL,
                                kind VARCHAR(16) NOT NULL,
                                allocated_paise BIGINT NOT NULL DEFAULT 0,
                                balance_paise BIGINT NOT NULL DEFAULT 0,
                                low_threshold_pct INTEGER NOT NULL DEFAULT 20,
                                default_split_pct FLOAT NOT NULL DEFAULT 0.0,
                                is_protected BOOLEAN NOT NULL DEFAULT 0,
                                is_hidden BOOLEAN NOT NULL DEFAULT 0,
                                is_archived BOOLEAN NOT NULL DEFAULT 0,
                                goal_target_paise BIGINT,
                                goal_deadline DATE,
                                created_at DATETIME NOT NULL,
                                updated_at DATETIME NOT NULL,
                                CONSTRAINT uq_bucket_user_name UNIQUE (user_id, name),
                                CONSTRAINT uq_bucket_user_slug UNIQUE (user_id, slug)
                            )
                            """
                        )
                    )
                    conn.execute(
                        text(
                            """
                            INSERT INTO buckets_migrated (
                                id, user_id, name, slug, kind, allocated_paise, balance_paise,
                                low_threshold_pct, default_split_pct, is_protected, is_hidden,
                                is_archived, goal_target_paise, goal_deadline, created_at, updated_at
                            )
                            SELECT
                                id, user_id, name, slug, kind, allocated_paise, balance_paise,
                                low_threshold_pct, default_split_pct, is_protected, is_hidden,
                                is_archived, goal_target_paise, goal_deadline, created_at, updated_at
                            FROM buckets
                            """
                        )
                    )
                    conn.execute(text("DROP TABLE buckets"))
                    conn.execute(text("ALTER TABLE buckets_migrated RENAME TO buckets"))
                    conn.execute(text("CREATE INDEX IF NOT EXISTS ix_buckets_user_id ON buckets (user_id)"))
                    conn.execute(text("CREATE INDEX IF NOT EXISTS ix_buckets_slug ON buckets (slug)"))
                    conn.execute(text("PRAGMA foreign_keys=ON"))

        if "expenses" in tables:
            exp_cols = {c["name"] for c in inspector.get_columns("expenses")}
            if "payment_mode" not in exp_cols:
                conn.execute(
                    text("ALTER TABLE expenses ADD COLUMN payment_mode VARCHAR(20) NOT NULL DEFAULT 'bucket'")
                )
            if "cash_lot_id" not in exp_cols:
                conn.execute(
                    text("ALTER TABLE expenses ADD COLUMN cash_lot_id VARCHAR(36)")
                )

        for tbl in tenant_tables:
            if tbl in tables:
                t_cols = {c["name"] for c in inspector.get_columns(tbl)}
                if "user_id" not in t_cols:
                    conn.execute(text(f"ALTER TABLE {tbl} ADD COLUMN user_id VARCHAR(36)"))
