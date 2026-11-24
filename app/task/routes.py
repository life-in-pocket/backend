from fastapi import APIRouter, Depends, status, Response, HTTPException
from sqlalchemy import select
from loguru import logger
from sqlalchemy.orm import contains_eager

from app.dependencies import SessionDep, CurrentUser
from app.task.schema import DayTaskResponse, BlockCreate, BlockUpdate, DayTaskTimeUpdate, DayTaskDescriptionUpdate, BlockStatisticResponse, CircleStatisticResponse, DayTaskActiveUpdate
from app.task.model import Task, DayTask, TaskActivePeriod
from app.task.service import OwnedDayTask, statistic_query, statistic_circle_query, ensure_day_tasks
import datetime

from app.user.schema import UserResponse

router_task = APIRouter(tags=["Tasks"], prefix="/days")

@router_task.get("/{date}/tasks", response_model=list[DayTaskResponse])
async def get_block(date: datetime.date, db: SessionDep, current_user: CurrentUser):
    await ensure_day_tasks(date, db, current_user)
    stmt = (
        select(DayTask)
        .join(DayTask.task)
        .where(DayTask.date == date, Task.owner_id == current_user.id)
        .where(DayTask.is_active == True)
        .options(contains_eager(DayTask.task))
    )
    result = await db.scalars(stmt)
    return result.all()

@router_task.get("/{date}/all-tasks", response_model=list[DayTaskResponse], status_code=status.HTTP_200_OK)
async def get_all_tasks(date: datetime.date, db: SessionDep, current_user: CurrentUser):
    await ensure_day_tasks(date, db, current_user)
    stmt = (
        select(DayTask)
        .join(DayTask.task)
        .where(DayTask.date == date, Task.owner_id == current_user.id)
        .options(contains_eager(DayTask.task))
    )
    result = await db.scalars(stmt)
    return result.all()

@router_task.post("/day-tasks", response_model=DayTaskResponse, status_code=status.HTTP_201_CREATED)
async def create_block(payload: BlockCreate, db: SessionDep, user: CurrentUser):
    existing = await db.scalar(
        select(Task).where(Task.title == payload.title, Task.owner_id == user.id)
    )
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Task already exists")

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
    logger.info("Data successfully created")
    return result

@router_task.put("/{day_task_id}", response_model=DayTaskResponse, status_code=status.HTTP_200_OK)
async def change_block(changed_task: OwnedDayTask, db: SessionDep, block: BlockUpdate):
    changed_task.task.title = block.title
    changed_task.time = block.time
    changed_task.target = block.target
    changed_task.is_active = block.is_active
    await db.commit()
    logger.info(f"Data with id: {changed_task.id}, successfully updated")
    return changed_task

@router_task.put("/{day_task_id}/description", response_model=DayTaskResponse, status_code=status.HTTP_200_OK)
async def update_description(update_task: OwnedDayTask, db: SessionDep, description_data: DayTaskDescriptionUpdate):
    update_task.description = description_data.description
    await db.commit()
    logger.info(f"Description with id: {update_task.id}, successfully updated")
    return update_task

@router_task.patch("/{day_task_id}/time", response_model=DayTaskResponse, status_code=status.HTTP_200_OK)
async def update_time(update_task: OwnedDayTask, db: SessionDep, time_data: DayTaskTimeUpdate):
    update_task.time = time_data.time
    await db.commit()
    logger.info(f"Time with id: {update_task.id}, successfully updated")
    return update_task

@router_task.patch("/{day_task_id}/active", response_model=DayTaskResponse, status_code=status.HTTP_200_OK)
async def update_active(update_task: OwnedDayTask, db: SessionDep, active: DayTaskActiveUpdate):
    update_task.is_active = active.status
    await db.commit()
    logger.info(f"Active with id: {update_task.id}, successfully updated")
    return update_task

@router_task.delete("/{day_task_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_block(delete_task: OwnedDayTask, db: SessionDep):
    await db.delete(delete_task)
    await db.commit()
    logger.info(f"Data with id: {delete_task.id}, successfully deleted")
    return Response(status_code=status.HTTP_204_NO_CONTENT)

@router_task.get("/user", response_model=UserResponse, status_code=status.HTTP_200_OK)
async def get_user(current_user: CurrentUser):
    return current_user

@router_task.get("/statistic", response_model=list[BlockStatisticResponse], status_code=status.HTTP_200_OK)
async def get_statistic(first_date: datetime.date, last_date: datetime.date, db: SessionDep, current_user: CurrentUser):
    statistic_data = await statistic_query(first_date, last_date, db, current_user)
    logger.info(f"Data with successfully fetched")
    return statistic_data

@router_task.get("/circle-statistic", response_model=list[CircleStatisticResponse], status_code=status.HTTP_200_OK)
async def get_circle_statistic(first_date: datetime.date, last_date: datetime.date, db: SessionDep, current_user: CurrentUser):
    statistic_data = await statistic_circle_query(first_date, last_date, db, current_user)
    logger.info(f"Data with successfully fetched")
    return statistic_data