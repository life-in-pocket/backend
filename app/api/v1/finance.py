import datetime

from fastapi import APIRouter
from loguru import logger

from app.finance.schemas import FinanceResponse, FinanceCreate, FinanceUpdate
from app.api.deps import SessionDep, CurrentUser
from app.finance.service import get_finance, create_finance_block, update_finance_block

router = APIRouter(tags=["finance"], prefix="/finance")

@router.get("/", response_model=list(FinanceResponse), status_code=200)
async def get_finance(first_date: datetime.date, last_date: datetime.date, db: SessionDep, user: CurrentUser):
    finances = await get_finance(first_date, last_date, db, user)
    logger.info("Fetch finance")
    return finances

@router.post("/create-finance-block", response_model=FinanceResponse, status_code=201)
async def create_finance_block(finance: FinanceCreate, db: SessionDep, user: CurrentUser):
    new_finance = create_finance_block(finance, db, user)
    logger.info("Create finance block")
    return new_finance

@router.put("/update-finance-block", response_model=FinanceResponse, status_code=200)
async def update_finance_block(finance: FinanceUpdate, db: SessionDep, user: CurrentUser):
    update_finance = await update_finance_block(finance, db, user)
    logger.info("Update finance block")
    return update_finance
