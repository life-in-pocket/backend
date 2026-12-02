import datetime

from fastapi import APIRouter, status
from loguru import logger

from app.api.deps import CurrentUser, SessionDep
from app.task.schemas import BlockStatisticResponse, CircleStatisticResponse
from app.task.service import statistic_circle_query, statistic_query

router = APIRouter(tags=["Statistics"], prefix="/statistic")

@router.get(
    "/histogram",
    response_model=list[BlockStatisticResponse],
    status_code=status.HTTP_200_OK,
)
async def get_statistic(
    first_date: datetime.date,
    last_date: datetime.date,
    db: SessionDep,
    current_user: CurrentUser,
):
    logger.info("Fetching histogram statistics")
    return await statistic_query(first_date, last_date, db, current_user)


@router.get(
    "/circle-statistic",
    response_model=list[CircleStatisticResponse],
    status_code=status.HTTP_200_OK,
)
async def get_circle_statistic(
    first_date: datetime.date,
    last_date: datetime.date,
    db: SessionDep,
    current_user: CurrentUser,
):
    logger.info("Fetching circle statistics")
    return await statistic_circle_query(first_date, last_date, db, current_user)


