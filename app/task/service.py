from collections import defaultdict
import datetime

from sqlalchemy import func, or_, select
from sqlalchemy.dialects import postgresql, sqlite
from sqlalchemy.ext.asyncio import AsyncSession

from app.task.model import DayTask, Task, TaskActivePeriod
from app.user.model import User


async def statistic_query(first_date: datetime.date, last_date: datetime.date, db: AsyncSession, user: User):
    stmt = (
        select(DayTask.id, Task.title, DayTask.date, DayTask.time)
        .join(DayTask.task)
        .where(Task.owner_id == user.id)
        .where(DayTask.date >= first_date, DayTask.date <= last_date)
        .order_by(Task.title, DayTask.date)
    )

    result = await db.execute(stmt)
    rows = result.all()

    grouped = defaultdict(list)
    for row in rows:
        grouped[row.title].append({
            "date": row.date,
            "time": row.time,
        })

    return [
        {"title": title, "records": records}
        for title, records in grouped.items()
    ]

async def statistic_circle_query(first_date: datetime.date, last_date: datetime.date, db: AsyncSession, user: User):
    stmt = (
        select(
            Task.title,
            func.sum(DayTask.time).label("uv")
        )
        .join(DayTask.task)
        .where(Task.owner_id == user.id)
        .where(DayTask.date >= first_date, DayTask.date <= last_date)
        .order_by(Task.title)
        .group_by(Task.title)
    )

    result = await db.execute(stmt)

    return [
        {"name": row.title, "uv": row.uv}
        for row in result
    ]

def _active_period_exists(date: datetime.date):
    return select(TaskActivePeriod.id).where(
        TaskActivePeriod.task_id == Task.id,
        TaskActivePeriod.start_date <= date,
        or_(
            TaskActivePeriod.end_date.is_(None),
            TaskActivePeriod.end_date >= date,
        ),
    ).exists()


async def _insert_day_tasks_ignoring_conflicts(
    db: AsyncSession, values: list[dict]
) -> None:
    if not values:
        return

    if db.bind.dialect.name == "postgresql":
        stmt = postgresql.insert(DayTask).values(values).on_conflict_do_nothing(
            constraint="uq_day_tasks_date"
        )
    else:
        stmt = sqlite.insert(DayTask).values(values).on_conflict_do_nothing(
            index_elements=["task_id", "date"]
        )
    await db.execute(stmt)


async def ensure_day_tasks(
    date: datetime.date,
    db: AsyncSession,
    user: User,
    *,
    commit: bool = True,
) -> None:
    active = _active_period_exists(date).correlate(Task)
    stmt = select(Task.id).where(
        Task.owner_id == user.id,
        Task.start_date <= date,
        active,
    )

    task_ids = (await db.scalars(stmt)).all()
    values = []
    for task_id in task_ids:
        latest = await db.scalar(
            select(DayTask)
            .where(DayTask.task_id == task_id)
            .order_by(DayTask.date.desc())
            .limit(1)
        )
        if (
            latest is None
            or not latest.is_active
            or latest.date + datetime.timedelta(days=1) != date
        ):
            continue

        values.append(
            {
                "task_id": task_id,
                "date": date,
                "time": latest.time,
                "target": latest.target,
                "description": latest.description,
                "is_active": True,
            }
        )

    await _insert_day_tasks_ignoring_conflicts(db, values)

    if commit:
        await db.commit()
    else:
        await db.flush()