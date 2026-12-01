from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    app_name: str = "AquaMonitor API"
    app_version: str = "0.2.0"
    app_env: str = "development"
    datasets_dir: str = "/app/datasets/raw"

    postgres_host: str = "db"
    postgres_port: int = 5432
    postgres_db: str = "aquamonitor"
    postgres_user: str = "aquamonitor_user"
    postgres_password: str = ""
    database_url: str | None = None

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def sqlalchemy_database_url(self) -> str:
        """Return the configured SQLAlchemy database URL."""
        if self.database_url:
            return self.database_url
        return (
            f"postgresql+psycopg://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()
