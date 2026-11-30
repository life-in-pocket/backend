from fastapi import APIRouter

from app.api.v1 import auth, tasks, users, statistic

router = APIRouter()
router.include_router(auth.router)
router.include_router(users.router)
router.include_router(tasks.router)
router.include_router(statistic.router)
