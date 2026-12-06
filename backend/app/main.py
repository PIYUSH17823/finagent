from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import agent, buckets, cash, dashboard, expenses, income, insights
from app.core.config import get_settings
from app.core.database import SessionLocal, init_db
from app.services.seed_service import seed_default_buckets

settings = get_settings()


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    with SessionLocal() as db:
        seed_default_buckets(db)
    yield


app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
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


@app.get("/health", tags=["System"])
def healthcheck() -> dict[str, str]:
    return {"status": "ok", "agent_mode": settings.agent_mode}
