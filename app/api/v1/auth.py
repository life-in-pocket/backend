from fastapi import APIRouter, HTTPException, BackgroundTasks
from sqlalchemy import select

from app.api.deps import SessionDep
from app.user.schemas import UserResponse, UserCreate, Token, UserLogin, VerifyIn, EmailIn
from app.user.model import User
from app.user.service import (
    authenticate_user,
    register_user,
    resend_verification as resend_verification_service,
    verify_user,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/register", response_model=UserResponse)
async def register(user: UserCreate, db: SessionDep, background_tasks: BackgroundTasks):
    existing_user = await db.scalar(select(User).where(User.email == user.email))
    if existing_user:
        raise HTTPException(status_code=400, detail="Email already registered")

    new_user = await register_user(db, user, background_tasks)
    return new_user

@router.post("/login", response_model=Token)
async def login(user_login: UserLogin, db: SessionDep):
    token = await authenticate_user(db, user_login)
    return Token(access_token=token, token_type="bearer")

@router.post("/verify")
async def verify_email(verify: VerifyIn, background: BackgroundTasks, db: SessionDep):
    await verify_user(db, verify.token, background)
    return {"message": "Email verified"}

@router.post("/resend-verification", status_code=202)
async def resend_verification(background_tasks: BackgroundTasks, db: SessionDep, address: EmailIn):
    await resend_verification_service(background_tasks, db, address)
    return {"message": "If the account exists, a new email was sent."}
