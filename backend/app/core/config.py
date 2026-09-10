from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    database_url: str = "sqlite:///./dev.db"
    redis_url: str = "redis://localhost:6379/0"
    api_key: str = "dev-key-change-me"
    frontend_origin: str = "http://localhost:3000"
    max_upload_mb: int = 10
    max_upload_rows: int = 50000
    sentry_dsn: str = ""
    env: str = "dev"

    class Config:
        env_file = ".env"
        extra = "ignore"


settings = Settings()
