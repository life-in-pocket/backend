import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    Float,
    ForeignKey,
    Index,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.user.model import User


class Task(Base):
    __tablename__ = "tasks"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    title: Mapped[str]
    target_default: Mapped[float] = mapped_column(Float)
    start_date: Mapped[datetime.date] = mapped_column(
        Date, nullable=False, default=datetime.date.today
    )
    time_default: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)

    day_tasks: Mapped[list["DayTask"]] = relationship(
        back_populates="task", cascade="all, delete-orphan"
    )
    owner: Mapped["User"] = relationship(back_populates="tasks")
    active_periods: Mapped[list["TaskActivePeriod"]] = relationship(
        back_populates="task", cascade="all, delete-orphan"
    )


class DayTask(Base):
    __tablename__ = "day_tasks"
    __table_args__ = (UniqueConstraint("task_id", "date", name="uq_day_tasks_date"),)

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    task_id: Mapped[int] = mapped_column(ForeignKey("tasks.id", ondelete="CASCADE"))
    date: Mapped[datetime.date] = mapped_column(Date)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    time: Mapped[float] = mapped_column(Float)
    target: Mapped[float] = mapped_column(Float)
    description: Mapped[str | None] = mapped_column(nullable=True, default=None)

    task: Mapped["Task"] = relationship(back_populates="day_tasks")

class TaskActivePeriod(Base):
    __tablename__ = "task_active_periods"
    __table_args__ = (
        CheckConstraint(
            "end_date IS NULL OR end_date >= start_date",
            name="ck_task_active_period_order",
        ),
        Index("ix_task_active_periods_task_start", "task_id", "start_date"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    task_id: Mapped[int] = mapped_column(
        ForeignKey("tasks.id", ondelete="CASCADE"), nullable=False, index=True
    )
    start_date: Mapped[datetime.date] = mapped_column(Date, nullable=False)
    end_date: Mapped[datetime.date | None] = mapped_column(Date, nullable=True)

    task: Mapped["Task"] = relationship(back_populates="active_periods")