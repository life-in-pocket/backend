from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncSession

_NORMALIZE_FINANCE_MONTHS = text(
    """
    UPDATE finance_month
    SET amount = -ABS(amount)
    WHERE amount > 0
      AND finance_id IN (
          SELECT f.id
          FROM finance f
          JOIN finance_type ft ON ft.id = f.finance_type_id
          WHERE ft.name = 'outcome'
      )
    """
)

_NORMALIZE_FINANCE_HISTORY = text(
    """
    UPDATE finance_history
    SET amount = -ABS(amount)
    WHERE amount > 0
      AND finance_type_id IN (
          SELECT id FROM finance_type WHERE name = 'outcome'
      )
    """
)

_DELETE_LEGACY_FINANCE_TYPES = text(
    """
    DELETE FROM finance_type
    WHERE name IN ('balance')
      AND id NOT IN (SELECT finance_type_id FROM finance)
      AND id NOT IN (SELECT finance_type_id FROM finance_history)
    """
)


async def normalize_finance_amounts(conn: AsyncConnection | AsyncSession) -> None:
    await conn.execute(_NORMALIZE_FINANCE_MONTHS)
    await conn.execute(_NORMALIZE_FINANCE_HISTORY)


async def remove_legacy_finance_types(conn: AsyncConnection | AsyncSession) -> None:
    await conn.execute(_DELETE_LEGACY_FINANCE_TYPES)
