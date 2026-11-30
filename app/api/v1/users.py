from fastapi import APIRouter, status

from app.api.deps import CurrentUser
from app.user.schemas import UserResponse

router = APIRouter(prefix="/users", tags=["Users"])


@router.get("/me", response_model=UserResponse, status_code=status.HTTP_200_OK)
async def get_user(current_user: CurrentUser):
    return current_user
