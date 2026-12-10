import datetime

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.finance.model import Finance, FinanceHistory, FinanceMonth, FinanceType
from app.finance.schemas import (
    FinanceCreate,
    FinanceHistoryRow,
    FinanceUpdate,
    MoneyUpdate,
)
from app.user.model import User


def _signed_amount(amount: float, finance_type: str) -> float:
    if finance_type == "outcome":
        return -abs(amount)
    if finance_type == "income":
        return abs(amount)
    return amount


def _history_date(value) -> datetime.date:
    if isinstance(value, datetime.datetime):
        if value.tzinfo is not None:
            value = value.astimezone()
        return value.date()
    return value


def _validate_date_range(first_date: datetime.date, last_date: datetime.date) -> None:
    if first_date > last_date:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="first_date must be before or equal to last_date",
        )


async def _get_finance_type_id(db: AsyncSession, finance_type_name: str) -> int:
    finance_type_id = await db.scalar(
        select(FinanceType.id).where(FinanceType.name == finance_type_name)
    )
    if finance_type_id is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Finance type not found")
    return finance_type_id


def _to_finance_response(row: tuple) -> dict:
    finance_id, title, amount, finance_type, start_date, end_date = row
    return {
        "id": finance_id,
        "title": title,
        "amount": amount,
        "finance_type": finance_type,
        "start_date": start_date,
        "end_date": end_date,
    }


async def get_finances(
    first_date: datetime.date,
    last_date: datetime.date,
    db: AsyncSession,
    user: User,
) -> list[dict]:
    _validate_date_range(first_date, last_date)

    stmt = (
        select(
            Finance.id,
            Finance.title,
            FinanceMonth.amount,
            FinanceType.name.label("finance_type"),
            FinanceMonth.start_date,
            FinanceMonth.end_date,
        )
        .join(FinanceMonth, FinanceMonth.finance_id == Finance.id)
        .join(FinanceType, FinanceType.id == Finance.finance_type_id)
        .where(Finance.owner_id == user.id)
        .where(FinanceMonth.start_date <= last_date)
        .where(FinanceMonth.end_date >= first_date)
        .order_by(FinanceMonth.start_date.desc(), Finance.id.desc())
    )

    rows = (await db.execute(stmt)).all()
    return [_to_finance_response(row) for row in rows]


async def create_finance_block(
    finance: FinanceCreate, db: AsyncSession, user: User
) -> dict:
    existing = await db.scalar(
        select(Finance.id).where(Finance.owner_id == user.id, Finance.title == finance.title)
    )
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Finance block already exists",
        )

    finance_type_id = await _get_finance_type_id(db, finance.finance_type)

    new_finance = Finance(
        owner_id=user.id,
        title=finance.title,
        finance_type_id=finance_type_id,
    )
    db.add(new_finance)
    await db.flush()

    new_month_finance = FinanceMonth(
        finance_id=new_finance.id,
        amount=_signed_amount(finance.amount, finance.finance_type),
        start_date=finance.start_date,
        end_date=finance.end_date,
    )
    db.add(new_month_finance)
    await db.commit()

    return {
        "id": new_finance.id,
        "title": new_finance.title,
        "amount": new_month_finance.amount,
        "finance_type": finance.finance_type,
        "start_date": new_month_finance.start_date,
        "end_date": new_month_finance.end_date,
    }


async def update_finance_block(
    finance_id: int, finance: FinanceUpdate, db: AsyncSession, user: User
) -> dict:
    stmt = (
        select(Finance, FinanceMonth)
        .join(FinanceMonth, FinanceMonth.finance_id == Finance.id)
        .where(Finance.id == finance_id)
        .where(Finance.owner_id == user.id)
        .where(FinanceMonth.start_date == finance.start_date)
        .where(FinanceMonth.end_date == finance.end_date)
    )
    result = (await db.execute(stmt)).first()
    if result is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Finance block not found")

    finance_row, finance_month = result
    finance_type_id = await _get_finance_type_id(db, finance.finance_type)

    finance_row.title = finance.title
    finance_row.finance_type_id = finance_type_id
    finance_month.amount = _signed_amount(finance.amount, finance.finance_type)
    finance_month.start_date = finance.start_date
    finance_month.end_date = finance.end_date

    await db.commit()

    return {
        "id": finance_row.id,
        "title": finance_row.title,
        "amount": finance_month.amount,
        "finance_type": finance.finance_type,
        "start_date": finance_month.start_date,
        "end_date": finance_month.end_date,
    }


async def delete_finance_block(finance_id: int, db: AsyncSession, user: User) -> None:
    finance_row = await db.scalar(
        select(Finance).where(Finance.id == finance_id, Finance.owner_id == user.id)
    )
    if finance_row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Finance block not found")

    await db.delete(finance_row)
    await db.commit()


async def get_money(db: AsyncSession, user: User) -> float:
    stmt = (
        select(func.coalesce(func.sum(FinanceMonth.amount), 0))
        .join(Finance, Finance.id == FinanceMonth.finance_id)
        .where(Finance.owner_id == user.id)
    )
    return float((await db.execute(stmt)).scalar_one())


async def create_history_row(
    finance: FinanceHistoryRow, db: AsyncSession, user: User
) -> FinanceHistory:
    finance_type_id = await _get_finance_type_id(db, finance.finance_type)

    history_row = FinanceHistory(
        owner_id=user.id,
        finance_type_id=finance_type_id,
        title=finance.title,
        amount=finance.amount,
        date=datetime.datetime.combine(finance.current_date, datetime.time.min),
    )
    db.add(history_row)
    return history_row


async def update_money(
    finance_id: int,
    current_date: datetime.date,
    finance: MoneyUpdate,
    db: AsyncSession,
    user: User,
) -> dict:
    stmt = (
        select(Finance, FinanceMonth, FinanceType.name)
        .join(FinanceMonth, FinanceMonth.finance_id == Finance.id)
        .join(FinanceType, FinanceType.id == Finance.finance_type_id)
        .where(Finance.id == finance_id)
        .where(Finance.owner_id == user.id)
        .where(FinanceMonth.start_date <= current_date)
        .where(FinanceMonth.end_date >= current_date)
    )
    result = (await db.execute(stmt)).first()
    if result is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Finance block not found for the given date",
        )

    finance_row, finance_month, finance_type_name = result
    delta = _signed_amount(finance.amount, finance_type_name)
    finance_month.amount += delta

    await create_history_row(
        FinanceHistoryRow(
            id=finance_row.id,
            title=finance.title or finance_row.title,
            amount=delta,
            finance_type=finance.finance_type or finance_type_name,
            current_date=current_date,
        ),
        db,
        user,
    )

    await db.commit()

    return {
        "id": finance_row.id,
        "title": finance_row.title,
        "amount": finance_month.amount,
        "finance_type": finance_type_name,
        "start_date": finance_month.start_date,
        "end_date": finance_month.end_date,
    }


async def get_history(
    current_date: datetime.date | None, db: AsyncSession, user: User
) -> list[dict]:
    stmt = (
        select(
            FinanceHistory.id,
            FinanceHistory.title,
            FinanceHistory.amount,
            FinanceType.name.label("finance_type"),
            FinanceHistory.date,
        )
        .join(FinanceType, FinanceType.id == FinanceHistory.finance_type_id)
        .where(FinanceHistory.owner_id == user.id)
        .order_by(FinanceHistory.date.desc(), FinanceHistory.id.desc())
    )
    rows = (await db.execute(stmt)).all()

    result = []
    for row in rows:
        row_date = _history_date(row.date)
        if current_date is not None and row_date != current_date:
            continue
        result.append(
            {
                "id": row.id,
                "title": row.title,
                "amount": row.amount,
                "finance_type": row.finance_type,
                "current_date": row_date,
            }
        )
    return result
