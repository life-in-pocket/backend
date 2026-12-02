import datetime

from fastapi import HTTPException, status
from sqlalchemy import func, or_, select
from sqlalchemy.dialects import postgresql, sqlite
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import contains_eager

from app.task.model import DayTask, Task, TaskActivePeriod
from app.task.schemas import (
    BlockCreate,
    BlockUpdate,
    DayTaskActiveUpdate,
    DayTaskDescriptionUpdate,
    DayTaskTimeUpdate,
)
from app.user.model import User


def _validate_date_range(first_date: datetime.date, last_date: datetime.date) -> None:
    if first_date > last_date:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="first_date must be before or equal to last_date",
        )


async def statistic_query(
    first_date: datetime.date, last_date: datetime.date, db: AsyncSession, user: User
):
    _validate_date_range(first_date, last_date)

    stmt = (
        select(Task.id, Task.title, DayTask.date, DayTask.time)
        .join(DayTask.task)
        .where(Task.owner_id == user.id)
        .where(DayTask.date >= first_date, DayTask.date <= last_date)
        .where(DayTask.is_active.is_(True))
        .order_by(Task.id, DayTask.date)
    )

    result = await db.execute(stmt)

    grouped: dict[int, dict] = {}
    for row in result:
        group = grouped.setdefault(row.id, {"title": row.title, "records": []})
        group["records"].append({"date": row.date, "time": row.time})

    return list(grouped.values())


async def statistic_circle_query(
    first_date: datetime.date, last_date: datetime.date, db: AsyncSession, user: User
):
    _validate_date_range(first_date, last_date)

    stmt = (
        select(Task.id, Task.title, func.sum(DayTask.time).label("uv"))
        .join(DayTask.task)
        .where(Task.owner_id == user.id)
        .where(DayTask.date >= first_date, DayTask.date <= last_date)
        .where(DayTask.is_active.is_(True))
        .order_by(Task.id)
        .group_by(Task.id, Task.title)
    )

    result = await db.execute(stmt)

    return [{"name": row.title, "uv": row.uv} for row in result]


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

    dialect = db.bind.dialect.name
    if dialect == "postgresql":
        stmt = postgresql.insert(DayTask).values(values).on_conflict_do_nothing(
            constraint="uq_day_tasks_date"
        )
    elif dialect == "sqlite":
        stmt = sqlite.insert(DayTask).values(values).on_conflict_do_nothing(
            index_elements=["task_id", "date"]
        )
    else:
        raise RuntimeError(f"Unsupported database dialect: {dialect}")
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


async def get_day_tasks(
    date: datetime.date, db: AsyncSession, user: User, *, active_only: bool
) -> list[DayTask]:
    await ensure_day_tasks(date, db, user)
    stmt = (
        select(DayTask)
        .join(DayTask.task)
        .where(DayTask.date == date, Task.owner_id == user.id)
        .options(contains_eager(DayTask.task))
        .order_by(DayTask.id)
    )
    if active_only:
        stmt = stmt.where(DayTask.is_active.is_(True))

    result = await db.scalars(stmt)
    return list(result.all())


async def create_block(
    payload: BlockCreate, db: AsyncSession, user: User
) -> DayTask:
    existing = await db.scalar(
        select(Task).where(Task.title == payload.title, Task.owner_id == user.id)
    )
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Task already exists"
        )

    new_task = Task(
        owner_id=user.id,
        title=payload.title,
        target_default=payload.target,
        time_default=payload.time,
        start_date=payload.date,
    )
    db.add(new_task)
    await db.flush()

    if payload.active:
        db.add(TaskActivePeriod(task_id=new_task.id, start_date=payload.date))
        await db.flush()

    new_day_task = DayTask(
        task_id=new_task.id,
        date=payload.date,
        time=payload.time,
        target=payload.target,
        description=payload.description,
        is_active=payload.active,
    )
    db.add(new_day_task)
    await db.commit()

    stmt = (
        select(DayTask)
        .join(DayTask.task)
        .where(DayTask.id == new_day_task.id, Task.owner_id == user.id)
        .options(contains_eager(DayTask.task))
    )
    result = await db.scalar(stmt)
    if result is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")
    return result


async def _sync_active_period(
    db: AsyncSession,
    task_id: int,
    status: bool,
    target_date: datetime.date,
) -> None:
    if status:
        period = await db.scalar(
            select(TaskActivePeriod.id).where(
                TaskActivePeriod.task_id == task_id,
                TaskActivePeriod.start_date <= target_date,
                or_(
                    TaskActivePeriod.end_date.is_(None),
                    TaskActivePeriod.end_date >= target_date,
                ),
            )
        )
        if period is None:
            db.add(TaskActivePeriod(task_id=task_id, start_date=target_date))
        return

    period = await db.scalar(
        select(TaskActivePeriod)
        .where(
            TaskActivePeriod.task_id == task_id,
            TaskActivePeriod.start_date <= target_date,
            TaskActivePeriod.end_date.is_(None),
        )
        .order_by(TaskActivePeriod.start_date.desc())
    )
    if period is not None:
        period.end_date = target_date


async def update_block(
    day_task: DayTask, block: BlockUpdate, db: AsyncSession
) -> DayTask:
    if block.date is not None and block.date != day_task.date:
        conflict = await db.scalar(
            select(DayTask.id).where(
                DayTask.task_id == day_task.task_id,
                DayTask.date == block.date,
                DayTask.id != day_task.id,
            )
        )
        if conflict is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="A task already exists for that date",
            )
        day_task.date = block.date

    active_changed = day_task.is_active != block.is_active
    day_task.task.title = block.title
    day_task.time = block.time
    day_task.target = block.target
    day_task.is_active = block.is_active

    if active_changed:
        await _sync_active_period(
            db, day_task.task_id, block.is_active, day_task.date
        )

    await db.commit()
    return day_task


async def update_day_task_description(
    day_task: DayTask, description_data: DayTaskDescriptionUpdate, db: AsyncSession
) -> DayTask:
    day_task.description = description_data.description
    await db.commit()
    return day_task


async def update_day_task_time(
    day_task: DayTask, time_data: DayTaskTimeUpdate, db: AsyncSession
) -> DayTask:
    day_task.time = time_data.time
    await db.commit()
    return day_task


async def update_day_task_active(
    day_task: DayTask, active: DayTaskActiveUpdate, db: AsyncSession
) -> DayTask:
    target_date = active.date or day_task.date
    await _sync_active_period(db, day_task.task_id, active.status, target_date)

    day_task.is_active = active.status
    await db.commit()
    return day_task


async def delete_day_task(day_task: DayTask, db: AsyncSession) -> None:
    task = day_task.task
    await db.delete(day_task)
    await db.flush()

    remaining = await db.scalar(
        select(func.count()).select_from(DayTask).where(DayTask.task_id == task.id)
    )
    if not remaining:
        await db.delete(task)

    await db.commit()
