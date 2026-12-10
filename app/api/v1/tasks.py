import datetime

from fastapi import APIRouter, Response, status
from loguru import logger

from app.api.deps import CurrentUser, OwnedDayTask, SessionDep
from app.task import service as task_service
from app.task.schemas import (
    BlockCreate,
    BlockUpdate,
    DayTaskActiveUpdate,
    DayTaskDescriptionUpdate,
    DayTaskResponse,
    DayTaskTimeUpdate,
)

router = APIRouter(tags=["Tasks"], prefix="/days")


@router.get("/{date}/tasks", response_model=list[DayTaskResponse])
async def get_block(date: datetime.date, db: SessionDep, current_user: CurrentUser):
    return await task_service.get_day_tasks(
        date, db, current_user, active_only=True
    )


@router.get(
    "/{date}/all-tasks",
    response_model=list[DayTaskResponse],
    status_code=status.HTTP_200_OK,
)
async def get_all_tasks(date: datetime.date, db: SessionDep, current_user: CurrentUser):
    return await task_service.get_day_tasks(
        date, db, current_user, active_only=False
    )


@router.get(
    "/{day_task_id}",
    response_model=DayTaskResponse,
    status_code=status.HTTP_200_OK,
)
async def get_block_by_id(block: OwnedDayTask):
    return block


@router.post(
    "/day-tasks", response_model=DayTaskResponse, status_code=status.HTTP_201_CREATED
)
async def create_block(payload: BlockCreate, db: SessionDep, user: CurrentUser):
    result = await task_service.create_block(payload, db, user)
    logger.info("Data successfully created")
    return result


@router.put(
    "/{day_task_id}", response_model=DayTaskResponse, status_code=status.HTTP_200_OK
)
async def change_block(changed_task: OwnedDayTask, db: SessionDep, block: BlockUpdate):
    result = await task_service.update_block(changed_task, block, db)
    logger.info(f"Data with id: {changed_task.id}, successfully updated")
    return result


@router.put(
    "/{day_task_id}/description",
    response_model=DayTaskResponse,
    status_code=status.HTTP_200_OK,
)
async def update_description(
    update_task: OwnedDayTask, db: SessionDep, description_data: DayTaskDescriptionUpdate
):
    result = await task_service.update_day_task_description(
        update_task, description_data, db
    )
    logger.info(f"Description with id: {update_task.id}, successfully updated")
    return result


@router.patch(
    "/{day_task_id}/time",
    response_model=DayTaskResponse,
    status_code=status.HTTP_200_OK,
)
async def update_time(
    update_task: OwnedDayTask, db: SessionDep, time_data: DayTaskTimeUpdate
):
    result = await task_service.update_day_task_time(update_task, time_data, db)
    logger.info(f"Time with id: {update_task.id}, successfully updated")
    return result


@router.patch(
    "/{day_task_id}/active",
    response_model=DayTaskResponse,
    status_code=status.HTTP_200_OK,
)
async def update_active(
    update_task: OwnedDayTask, db: SessionDep, active: DayTaskActiveUpdate
):
    result = await task_service.update_day_task_active(update_task, active, db)
    logger.info(f"Active with id: {update_task.id}, successfully updated")
    return result


@router.delete("/{day_task_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_block(delete_task: OwnedDayTask, db: SessionDep):
    await task_service.delete_day_task(delete_task, db)
    logger.info(f"Data with id: {delete_task.id}, successfully deleted")
    return Response(status_code=status.HTTP_204_NO_CONTENT)
