from fastapi import APIRouter, BackgroundTasks

from app.api.deps import SessionDep
from app.user import service as user_service
from app.user.schemas import EmailIn, Token, UserCreate, UserLogin, UserResponse, VerifyIn

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/register", response_model=UserResponse)
async def register(user: UserCreate, db: SessionDep, background_tasks: BackgroundTasks):
    return await user_service.register_user(db, user, background_tasks)


@router.post("/login", response_model=Token)
async def login(user_login: UserLogin, db: SessionDep):
    token = await user_service.authenticate_user(db, user_login)
    return Token(access_token=token, token_type="bearer")


@router.post("/verify")
async def verify_email(verify: VerifyIn, background: BackgroundTasks, db: SessionDep):
    await user_service.verify_user(db, verify.token, background)
    return {"message": "Email verified"}


@router.post("/resend-verification", status_code=202)
async def resend_verification(
    background_tasks: BackgroundTasks, db: SessionDep, address: EmailIn
):
    await user_service.resend_verification(db, address, background_tasks)
    return {"message": "If the account exists, a new email was sent."}
