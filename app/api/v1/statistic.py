from fastapi import APIRouter, status
from datetime import datetime
from loguru import logger

from app.api.deps import SessionDep, CurrentUser
from app.task.schemas import CircleStatisticResponse, BlockStatisticResponse
from app.task.service import statistic_circle_query, statistic_query

router = APIRouter(tags=["statistic"], prefix="/statistic")

@router.get("/histogram", response_model=list[BlockStatisticResponse], status_code=status.HTTP_200_OK)
async def get_statistic(first_date: datetime.date, last_date: datetime.date, db: SessionDep, current_user: CurrentUser):
    statistic_data = await statistic_query(first_date, last_date, db, current_user)
    logger.info(f"Data with successfully fetched")
    return statistic_data

@router.get("/circle-statistic", response_model=list[CircleStatisticResponse], status_code=status.HTTP_200_OK)
async def get_circle_statistic(first_date: datetime.date, last_date: datetime.date, db: SessionDep, current_user: CurrentUser):
    statistic_data = await statistic_circle_query(first_date, last_date, db, current_user)
    logger.info(f"Data with successfully fetched")
    return statistic_data