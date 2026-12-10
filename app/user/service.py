import hashlib
import logging
import secrets
from datetime import UTC, datetime, timedelta

from fastapi import BackgroundTasks, HTTPException
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import redis as redis_module
from app.core.config import settings
from app.core.mail import send_email
from app.core.security import create_access_token, hash_password, verify_password
from app.user.model import User
from app.user.schemas import EmailIn, UserCreate, UserLogin

logger = logging.getLogger(__name__)

VERIFY_TTL = timedelta(hours=24)
MAX_LOGIN_ATTEMPTS = 5
LOCK_SECONDS = 15 * 60
LOCK_MAIL_SECONDS = 60


def create_verification_token() -> tuple[str, str]:
    token = secrets.token_urlsafe(32)
    return token, hash_token(token)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def verification_expiry() -> datetime:
    return datetime.now(UTC) + VERIFY_TTL


async def send_verification_email(email: str, username: str, token: str) -> None:
    link = f"{settings.FRONTEND_URL}/verify-email?token={token}"
    try:
        await send_email(
            to=email,
            subject="Verify your email",
            template_name="verify_email.html",
            context={"username": username, "link": link},
        )
    except Exception:
        logger.exception("Failed to send verification email to %s", email)


async def send_welcome_email(email: str, username: str) -> None:
    try:
        await send_email(
            to=email,
            subject="Welcome to Pocket",
            template_name="welcome.html",
            context={"username": username, "frontend_url": settings.FRONTEND_URL},
        )
    except Exception:
        logger.exception("Failed to send welcome email to %s", email)

def as_utc(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value


async def register_user(
    db: AsyncSession, user: UserCreate, background_tasks: BackgroundTasks
) -> User:
    email = user.email.lower()
    existing = await db.scalar(
        select(User.id).where(func.lower(User.email) == email)
    )
    if existing is not None:
        raise HTTPException(status_code=400, detail="Email already registered")

    token, token_hash = create_verification_token()

    new_user = User(
        username=user.username,
        email=email,
        hashed_password=hash_password(user.password),
        email_verified=False,
        verification_token_hash=token_hash,
        verification_token_expires_at=verification_expiry(),
    )

    db.add(new_user)
    await db.commit()
    await db.refresh(new_user)

    background_tasks.add_task(send_verification_email, email, user.username, token)

    return new_user


async def authenticate_user(db: AsyncSession, user_login: UserLogin) -> str:
    email = user_login.email.lower()
    attempts_key = f"login_attempts:{email}"
    redis = redis_module.redis_client

    attempts = int(await redis.get(attempts_key) or 0)
    if attempts >= MAX_LOGIN_ATTEMPTS:
        raise HTTPException(status_code=429, detail="Too many attempts. Try again later.")

    user = await db.scalar(select(User).where(func.lower(User.email) == email))
    if user is None or not verify_password(user_login.password, user.hashed_password):
        count = await redis.incr(attempts_key)
        if count == 1:
            await redis.expire(attempts_key, LOCK_SECONDS)
        raise HTTPException(status_code=401, detail="Invalid credentials")

    if not user.email_verified:
        raise HTTPException(status_code=403, detail="Please verify your email first")

    await redis.delete(attempts_key)

    token = create_access_token({"sub": str(user.id)})
    return token


async def verify_user(db: AsyncSession, token: str, background: BackgroundTasks) -> None:
    user = await db.scalar(
        select(User).where(User.verification_token_hash == hash_token(token))
    )
    expires = as_utc(user.verification_token_expires_at) if user else None
    if user is None or expires is None or expires < datetime.now(UTC):
        raise HTTPException(status_code=400, detail="Invalid or expired token")

    user.email_verified = True
    user.verification_token_hash = None
    user.verification_token_expires_at = None
    await db.commit()

    if settings.SEND_WELCOME_EMAIL:
        background.add_task(send_welcome_email, user.email, user.username)


async def resend_verification(
    db: AsyncSession, address: EmailIn, background_tasks: BackgroundTasks
) -> None:
    cooldown_key = f"resend_verification:{address.email.lower()}"
    redis = redis_module.redis_client
    if await redis.exists(cooldown_key):
        raise HTTPException(status_code=429, detail="Please wait before requesting another email")

    await redis.set(cooldown_key, "1", ex=LOCK_MAIL_SECONDS)

    user = await db.scalar(
        select(User).where(func.lower(User.email) == address.email.lower())
    )
    if user and not user.email_verified:
        token, token_hash = create_verification_token()
        user.verification_token_hash = token_hash
        user.verification_token_expires_at = verification_expiry()
        await db.commit()
        background_tasks.add_task(send_verification_email, user.email, user.username, token)