from datetime import datetime

from sqlalchemy.orm import mapped_column, Mapped, relationship
from sqlalchemy import ForeignKey, UniqueConstraint

from app.db.base import Base

class Finance(Base):
    __tablename__ = "finance"

    id: Mapped[int] = mapped_column(primary_key=True, auto_increment=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("user.id"))
    finance_type_id: Mapped[int] = mapped_column(ForeignKey("finance_type.id"))
    title: Mapped[str]


class FinanceMonth(Base):
    __tablename__ = "finance_month"
    id: Mapped[int] = mapped_column(primary_key=True, auto_increment=True)
    finance_id: Mapped[int] = mapped_column(ForeignKey("finance.id"))
    start_date: Mapped[datetime]
    end_date: Mapped[datetime]
    amount: Mapped[float]

    finance: Mapped["Finance"] = relationship(back_populates="finance_month")
    

class FinanceType(Base):
    __tablename__ = "finance_type"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(UniqueConstraint("name"))


class FinanceHistory(Base):
    __tablename__ = "finance_history"

    id: Mapped[int] = mapped_column(primary_key=True, auto_increment=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("user.id"))
    finance_type_id: Mapped[int] = mapped_column(ForeignKey("finance_type.id"))
    title: Mapped[str]
    date: Mapped[datetime]
    amount: Mapped[float]