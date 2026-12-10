import datetime

from sqlalchemy import Date, DateTime, Float, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class FinanceType(Base):
    __tablename__ = "finance_type"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(50), unique=True)

    finances: Mapped[list["Finance"]] = relationship(back_populates="finance_type")
    history_rows: Mapped[list["FinanceHistory"]] = relationship(back_populates="finance_type")


class Finance(Base):
    __tablename__ = "finance"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    finance_type_id: Mapped[int] = mapped_column(ForeignKey("finance_type.id"), index=True)
    title: Mapped[str] = mapped_column(String(200))

    finance_type: Mapped["FinanceType"] = relationship(back_populates="finances")
    months: Mapped[list["FinanceMonth"]] = relationship(
        back_populates="finance", cascade="all, delete-orphan"
    )


class FinanceMonth(Base):
    __tablename__ = "finance_month"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    finance_id: Mapped[int] = mapped_column(
        ForeignKey("finance.id", ondelete="CASCADE"), index=True
    )
    start_date: Mapped[datetime.date] = mapped_column(Date)
    end_date: Mapped[datetime.date] = mapped_column(Date)
    amount: Mapped[float] = mapped_column(Float)

    finance: Mapped["Finance"] = relationship(back_populates="months")


class FinanceHistory(Base):
    __tablename__ = "finance_history"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    finance_type_id: Mapped[int] = mapped_column(ForeignKey("finance_type.id"), index=True)
    title: Mapped[str] = mapped_column(String(200))
    date: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True))
    amount: Mapped[float] = mapped_column(Float)

    finance_type: Mapped["FinanceType"] = relationship(back_populates="history_rows")