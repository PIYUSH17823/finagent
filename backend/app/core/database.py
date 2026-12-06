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
    from app.models import ledger, memory, reminder  # noqa: F401

    Base.metadata.create_all(bind=engine)
    inspector = inspect(engine)
    tables = set(inspector.get_table_names())
    if "buckets" in tables:
        cols = {c["name"] for c in inspector.get_columns("buckets")}
        if "is_hidden" not in cols:
            with engine.begin() as conn:
                conn.execute(
                    text("ALTER TABLE buckets ADD COLUMN is_hidden BOOLEAN NOT NULL DEFAULT false")
                )
    if "expenses" in tables:
        exp_cols = {c["name"] for c in inspector.get_columns("expenses")}
        with engine.begin() as conn:
            if "payment_mode" not in exp_cols:
                conn.execute(
                    text("ALTER TABLE expenses ADD COLUMN payment_mode VARCHAR(20) NOT NULL DEFAULT 'bucket'")
                )
            if "cash_lot_id" not in exp_cols:
                conn.execute(
                    text("ALTER TABLE expenses ADD COLUMN cash_lot_id VARCHAR(36)")
                )
