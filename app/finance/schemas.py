import datetime

from pydantic import AliasChoices, BaseModel, Field


class FinanceCreate(BaseModel):
    title: str
    amount: float
    finance_type: str = Field(
        validation_alias=AliasChoices("finance_type", "type"),
    )
    start_date: datetime.date = Field(
        validation_alias=AliasChoices("start_date", "startDate"),
    )
    end_date: datetime.date = Field(
        validation_alias=AliasChoices("end_date", "endDate"),
    )


class FinanceResponse(FinanceCreate):
    id: int


class FinanceUpdate(FinanceCreate):
    pass


class MoneyUpdate(BaseModel):
    amount: float
    title: str | None = None
    finance_type: str | None = None


class FinanceHistoryRow(BaseModel):
    id: int
    title: str
    amount: float
    finance_type: str
    current_date: datetime.date

