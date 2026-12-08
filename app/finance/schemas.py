import datetime

from pydantic import BaseModel


class FinanceCreate(BaseModel):
    title: str
    amount: float
    finance_type: str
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
    finance_type: str
    current_date: datetime.date

