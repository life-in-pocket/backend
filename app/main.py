from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import inspect, text

from app.api.v1.router import router as api_router
from app.core.config import settings
from app.db.base import Base
from app.db.session import engine
from app.finance.migrations import (
    normalize_finance_amounts,
    remove_legacy_finance_types,
)
from app.finance.seed import seed_finance_types


def _rename_legacy_active_period_table(sync_conn) -> None:

    tables = inspect(sync_conn).get_table_names()
    if "tasks_active_period" in tables and "task_active_periods" not in tables:
        sync_conn.execute(
            text("ALTER TABLE tasks_active_period RENAME TO task_active_periods")
        )


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with engine.begin() as conn:
        await conn.run_sync(_rename_legacy_active_period_table)
        await conn.run_sync(Base.metadata.create_all)
        await seed_finance_types(conn)
        await remove_legacy_finance_types(conn)
        await normalize_finance_amounts(conn)
    yield

    await engine.dispose()

app = FastAPI(title="pocket", lifespan=lifespan)


@app.get("/health", tags=["Health"])
async def health() -> dict[str, str]:
    return {"status": "ok"}


app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.BACKEND_CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router)
