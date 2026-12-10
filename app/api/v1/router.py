from fastapi import APIRouter

from app.api.v1 import auth, finance, library, statistic, tasks, users

router = APIRouter()
router.include_router(auth.router)
router.include_router(users.router)
router.include_router(tasks.router)
router.include_router(statistic.router)
router.include_router(library.router)
router.include_router(finance.router)
