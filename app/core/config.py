from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    # App
    APP_NAME: str = "SaaS Notification System"
    ENVIRONMENT: str = "development"
    DEBUG: bool = True
    SECRET_KEY: str = "change-me-in-production"

    # Database
    DATABASE_URL: str = "postgresql+asyncpg://postgres:password@localhost:5432/saas_notify"

    # AWS
    AWS_REGION: str = "ap-south-1"
    AWS_ACCESS_KEY_ID: Optional[str] = None
    AWS_SECRET_ACCESS_KEY: Optional[str] = None
    AWS_SES_SENDER: str = "no-reply@example.com"
    AWS_SQS_QUEUE_URL: Optional[str] = None

    # Notification defaults
    MAX_RETRY_ATTEMPTS: int = 3
    RETRY_BACKOFF_BASE: int = 2  # seconds, exponential

    class Config:
        env_file = ".env"
        case_sensitive = True


settings = Settings()
