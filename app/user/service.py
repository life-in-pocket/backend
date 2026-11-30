import hashlib
import logging
import secrets
from fastapi import BackgroundTasks
from datetime import datetime, timedelta, timezone

from app.core.config import settings
from app.core.mail import send_email
from app.api.deps import SessionDep
from app.user.schemas import UserCreate, UserResponse
from app.user.model import User
from app.core.security import hash_password

logger = logging.getLogger(__name__)

VERIFY_TTL = timedelta(hours=24)
MAX_LOGIN_ATTEMPTS = 5
LOCK_SECONDS = 15 * 60
LOCK_MAIL_SECONDS = 60


def create_verification_token() -> tuple[str, str]:
    token = secrets.token_urlsafe(32)
    print("token:", token)
    print("hash:", hash_token(token))
    return token, hash_token(token)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def verification_expiry() -> datetime:
    return datetime.now(timezone.utc) + VERIFY_TTL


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
        return value.replace(tzinfo=timezone.utc)
    return value

async def register_user(db: SessionDep, user: UserCreate, background_tasks: BackgroundTasks) -> User:
    token, token_hash = create_verification_token()

    new_user = User(
        username=user.username,
        email=user.email,
        hashed_password=hash_password(user.password),
        email_verified=False,
        verification_token_hash=token_hash,
        verification_token_expires_at=datetime.now(timezone.utc) + VERIFY_TTL,
    )

    db.add(new_user)
    await db.commit()
    await db.refresh(new_user)

    background_tasks.add_task(send_verification_email, user.email, user.username, token)

    return new_user

# async def authenticate_user(db: SessionDep, user: User) -> str: