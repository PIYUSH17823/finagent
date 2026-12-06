import asyncio
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api.routes import (
    agent,
    buckets,
    cash,
    dashboard,
    expenses,
    income,
    insights,
    reminders,
)
from app.core.config import get_settings
from app.core.database import SessionLocal, init_db
from app.jobs.scheduler import reminder_loop
from app.services.seed_service import seed_default_buckets

settings = get_settings()
STATIC_DIR = Path(__file__).resolve().parent.parent / "static"


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    with SessionLocal() as db:
        seed_default_buckets(db)

    stop_event = asyncio.Event()
    scheduler_task = asyncio.create_task(reminder_loop(stop_event))
    try:
        yield
    finally:
        stop_event.set()
        await scheduler_task


app = FastAPI(
    title=settings.app_name,
    version="0.4.0",
    description="Deterministic financial ledger + multi-agent AI personal finance backend.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(dashboard.router, prefix="/api/v1")
app.include_router(buckets.router, prefix="/api/v1")
app.include_router(cash.router, prefix="/api/v1")
app.include_router(income.router, prefix="/api/v1")
app.include_router(expenses.router, prefix="/api/v1")
app.include_router(agent.router, prefix="/api/v1")
app.include_router(insights.router, prefix="/api/v1")
app.include_router(reminders.router, prefix="/api/v1")


@app.get("/health", tags=["System"])
def healthcheck() -> dict[str, str]:
    return {"status": "ok", "agent_mode": settings.agent_mode}


if STATIC_DIR.exists():
    assets_dir = STATIC_DIR / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=assets_dir), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    def serve_spa(full_path: str):
        if full_path.startswith("api/") or full_path in {"docs", "redoc", "openapi.json"}:
            raise HTTPException(status_code=404, detail="Not found")
        candidate = STATIC_DIR / full_path
        if full_path and candidate.is_file():
            return FileResponse(candidate)
        return FileResponse(STATIC_DIR / "index.html")
