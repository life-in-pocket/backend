from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import inspect, text
from app.core.config import settings
from app.task.routes import router_task
from app.user.routes import router_user
from app.database import engine, Base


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

app.include_router(router_task)
app.include_router(router_user)