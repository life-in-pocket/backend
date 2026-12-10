import datetime

from fastapi import APIRouter, Response, status
from loguru import logger

from app.api.deps import CurrentUser, SessionDep
from app.finance import service as finance_service
from app.finance.schemas import (
    FinanceCreate,
    FinanceHistoryRow,
    FinanceResponse,
    FinanceUpdate,
    MoneyUpdate,
)

router = APIRouter(tags=["finance"], prefix="/finance")


@router.get("/", response_model=list[FinanceResponse], status_code=status.HTTP_200_OK)
async def get_finances(
    first_date: datetime.date,
    last_date: datetime.date,
    db: SessionDep,
    user: CurrentUser,
):
    finances = await finance_service.get_finances(first_date, last_date, db, user)
    logger.info("Fetch finance")
    return finances


@router.post(
    "/create-finance-block",
    response_model=FinanceResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_finance_block(finance: FinanceCreate, db: SessionDep, user: CurrentUser):
    new_finance = await finance_service.create_finance_block(finance, db, user)
    logger.info("Create finance block")
    return new_finance


@router.put(
    "/update-finance-block/{finance_id}",
    response_model=FinanceResponse,
    status_code=status.HTTP_200_OK,
)
async def update_finance_block(
    finance_id: int, finance: FinanceUpdate, db: SessionDep, user: CurrentUser
):
    updated_finance = await finance_service.update_finance_block(
        finance_id, finance, db, user
    )
    logger.info("Update finance block")
    return updated_finance


@router.delete("/delete-finance-block/{finance_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_finance_block(finance_id: int, db: SessionDep, user: CurrentUser):
    await finance_service.delete_finance_block(finance_id, db, user)
    logger.info("Delete finance block")
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/money", response_model=float, status_code=status.HTTP_200_OK)
async def get_money(db: SessionDep, user: CurrentUser):
    money = await finance_service.get_money(db, user)
    logger.info("Get money")
    return money


@router.api_route(
    "/change-amount/{finance_id}",
    methods=["PATCH", "PUT"],
    response_model=FinanceResponse,
    status_code=status.HTTP_200_OK,
)
async def update_money(
    finance_id: int,
    current_date: datetime.date,
    finance: MoneyUpdate,
    db: SessionDep,
    user: CurrentUser,
):
    updated_amount = await finance_service.update_money(
        finance_id, current_date, finance, db, user
    )
    logger.info("Update money")
    return updated_amount


@router.get("/history", response_model=list[FinanceHistoryRow], status_code=status.HTTP_200_OK)
async def get_history(
    db: SessionDep,
    user: CurrentUser,
    current_date: datetime.date | None = None,
):
    history = await finance_service.get_history(current_date, db, user)
    logger.info("Get history")
    return history
