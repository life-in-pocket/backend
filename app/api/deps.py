from collections.abc import AsyncGenerator
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import contains_eager

from app.core.config import settings
from app.db.session import async_session
from app.task.model import DayTask, Task
from app.user.model import User

bearer_schema = HTTPBearer(auto_error=False)

async def get_db() -> AsyncGenerator[AsyncSession]:
    async with async_session() as session:
        yield session

async def get_current_user(
    db: Annotated[AsyncSession, Depends(get_db)],
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_schema)],
) -> User:
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired token",
        headers={"WWW-Authenticate": "Bearer"},
    )

    if credentials is None:
        raise unauthorized

    try:
        payload = jwt.decode(
            credentials.credentials,
            settings.SECRET_KEY,
            algorithms=[settings.ALGORITHM],
        )
        user_id = int(payload["sub"])
    except (jwt.InvalidTokenError, KeyError, ValueError):
        raise unauthorized

    user = await db.get(User, user_id)
    if user is None:
        raise unauthorized
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]
SessionDep = Annotated[AsyncSession, Depends(get_db)]

async def get_owned_day_task(day_task_id: int, db: SessionDep, user: CurrentUser):
    stmt = (
        select(DayTask)
        .join(DayTask.task)
        .where(DayTask.id == day_task_id, Task.owner_id == user.id)
        .options(contains_eager(DayTask.task))
    )

    day_task = await db.scalar(stmt)
    if day_task is None:
        raise HTTPException(status_code=404, detail="Task not found")
    return day_task


OwnedDayTask = Annotated[DayTask, Depends(get_owned_day_task)]



