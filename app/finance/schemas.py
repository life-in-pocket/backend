from datetime import datetime

from pydantic import BaseModel

from app.finance.model import FinanceType


class FinanceCreate(BaseModel):
    title: str
    amount: float
    finance_type: FinanceType
    start_date: datetime.date
    end_date: datetime.date

class FinanceResponse(FinanceCreate):
    id: int

class FinanceUpdate(FinanceCreate):
    id: int

class FinanceHistoryRow(BaseModel):
    id: int
    title: str
    amount: float
    finance_type: FinanceType
    current_date: datetime.date

