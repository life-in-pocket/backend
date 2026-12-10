from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncSession

DEFAULT_FINANCE_TYPES = ("income", "outcome")

_INSERT_FINANCE_TYPE = text(
    "INSERT INTO finance_type (name) VALUES (:name) ON CONFLICT (name) DO NOTHING"
)


async def seed_finance_types(conn: AsyncConnection | AsyncSession) -> None:
    for name in DEFAULT_FINANCE_TYPES:
        await conn.execute(_INSERT_FINANCE_TYPE, {"name": name})
