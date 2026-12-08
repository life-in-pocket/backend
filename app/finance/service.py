from datetime import datetime

from sqlalchemy import select, func
from sqlalchemy.orm import contains_eager
from sqlalchemy.ext.asyncio import AsyncSession
from fastapi import HTTPException

from app.finance.schemas import FinanceResponse, FinanceCreate, FinanceUpdate, FinanceHistoryRow
from app.user.model import User
from app.finance.model import Finance, FinanceType, FinanceMonth, FinanceHistory


async def get_finance(first_date: datetime.date, last_date: datetime.date, db: AsyncSession, user: User) -> list(Finance):
    stmt = (
        select(Finance.id, Finance.title, Finance.amount, FinanceType.name, Finance.start_date, Finance.end_date)
        .join(FinanceType)
        .where(User.id == user.id)
        .where(first_date >= Finance.start_date)
        .where(last_date <= Finance.end_date)
    )

    result = await db.execute(stmt).scalars()

    return result

async def create_finance_block(finance: FinanceCreate, db: AsyncSession, user: User) -> FinanceResponse:
    stmt = (
        select(Finance.id, Finance.title, Finance.amount, FinanceType.name)
        .join(FinanceType)
        .where(User.id == user.id)
        .where(Finance.title == finance.title)
    )

    existing = await db.execute(stmt).scalar()

    if existing is None:
        raise HTTPException(status_code=404, detail="Block not found")

    finance_type_id = (
        select(FinanceType.id)
        .where(finance.finance_type == FinanceType.name)
    )

    finance_type_id = await db.execute(finance_type_id)

    new_finance = Finance(
        owner_id=user.id,
        title=finance.title,
        finance_type_id=finance_type_id
    )

    db.add(new_finance)
    db.commit()

    stmt = (
        select(Finance)
        .where(Finance.title == finance.title)
    )

    new_finance = await db.execute(stmt).scalar()

    new_month_finance = FinanceMonth(
        finance_id=new_finance.id,
        amount=finance.amount,
        start_date=finance.start_date,
        end_date=finance.end_date
    )

    db.add(new_month_finance)
    await db.commit()

    stmt = (
        select(Finance.id, Finance.title, FinanceMonth.amount, FinanceType.name, FinanceMonth.start_date, FinanceMonth.end_date)
        .join(FinanceMonth)
        .where(Finance.title == finance.title)
        .where(User.id == user.id)
    )

    new_finance = await db.execute(stmt).scalar()

    return new_finance

async def update_finance_block(finance: FinanceUpdate, db: AsyncSession, user: User) -> FinanceResponse:
    stmt = (
        select(FinanceMonth)
        .join(Finance)
        .join(FinanceType)
        .where(finance.id == FinanceMonth.id)
        .where(User.id == user.id)
        .options(contains_eager(FinanceMonth.finance))
    )

    update_finance = db.execute(stmt)

    update_finance.finance.title = finance.title
    update_finance.amount = finance.amount

    await db.commit()
    await db.refresh(update_finance)

    return update_finance


async def delete_finance_block(finance: FinanceResponse, db: AsyncSession, user: User) -> FinanceResponse:
    stmt = (
        select(Finance)
        .where(Finance.id == finance.id)
    )

    deleted_finance = await db.execute(stmt).scalar()

    await db.delete(deleted_finance)
    await db.commit()

    return deleted_finance

async def get_money(db: AsyncSession, user: User) -> int:
    stmt = (
        select(func.sum(FinanceMonth.amount))
        .join(Finance)
        .where(Finance.owner_id == user.id)
        .group_by(Finance.owner_id)
    )

    result = await db.execute(stmt).scalar()
    return result

async def history_create_row(finance: FinanceHistoryRow, db: AsyncSession, user: User) -> None:

    finance_type_id = (
        select(FinanceType.id)
        .where(finance.finance_type == FinanceType.name)
    )

    finance_type_id = await db.execute(finance_type_id)

    history_row = FinanceHistory(
        owner_id=user.id,
        finance_type_id=finance_type_id,
        title=finance.title,
        amount=finance.amount,
        date=finance.current_date
    )

    db.add(history_row)
    await db.commit()


async def update_money(finance: FinanceHistoryRow, db: AsyncSession, user: User):
    stmt = (
        select(Finance)
        .where(finance.id == Finance.id)
        .where(Finance.owner_id == user.id)
    )

    new_money = await db.execute(stmt).scalar()

    new_money.amount += finance.amount

    await history_create_row(finance, db, user)

    await db.commit()
    await db.refresh(new_money)

    return new_money

async def get_history(db: AsyncSession, user: User) -> list(FinanceResponse):
    stmt = (
        select(FinanceHistory)
        .where(FinanceHistory.owner_id == user.id)
        .order_by(FinanceHistory.date)
    )

    history = await db.execute(stmt).scalars()

    return history

