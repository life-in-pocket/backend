from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    BACKEND_CORS_ORIGINS: list[str] = [
        "http://localhost:5173",
        "http://localhost:3000",
    ]

    FRONTEND_URL: str = "http://localhost:5173"

    REDIS_URL: str

    DATABASE_URL: str
    SECRET_KEY: str
    ALGORITHM: str
    MAIL_USERNAME: str
    MAIL_PASSWORD: str
    MAIL_FROM:str
    MAIL_PORT: int
    MAIL_SERVER: str
    MAIL_FROM_NAME: str
    SEND_WELCOME_EMAIL: bool = False
    MAIL_STARTTLS: bool = True
    MAIL_SSL_TLS: bool = False
    USE_CREDENTIALS: bool = True
    VALIDATE_CERTS: bool = True

    SQL_ECHO: bool = False
    TEMPLATE_DIR: Path = Path(__file__).resolve().parents[1] / "templates"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

settings = Settings()
