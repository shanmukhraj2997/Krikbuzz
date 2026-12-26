from functools import lru_cache
from typing import List
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # App
    APP_ENV: str = "development"
    LOG_LEVEL: str = "INFO"
    CORS_ORIGINS: str = "http://localhost:3000,http://127.0.0.1:3000"

    # Database
    DATABASE_URL: str = "sqlite+aiosqlite:///./krikbuzz_dev.db"
    DATABASE_SYNC_URL: str = "sqlite:///./krikbuzz_dev.db"

    # Redis
    REDIS_URL: str = "redis://localhost:6379/0"

    # Auth / JWT
    JWT_SECRET_KEY: str = "dev-insecure-secret-change-me-in-production-32chars"
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_MINUTES: int = 1440

    # Seeded Admin
    ADMIN_EMAIL: str = "admin@krikbuzz.app"
    ADMIN_PASSWORD: str = "AdminChangeMe123!"
    ADMIN_NAME: str = "Match Referee"

    # Demo Simulator
    DEMO_SIMULATOR_ENABLED: bool = True
    DEMO_MATCH_ID: str = "demo"
    DEMO_MATCH_TITLE: str = "Mumbai Titans vs Bengaluru Strikers"
    DEMO_TEAM_A: str = "Mumbai Titans"
    DEMO_TEAM_B: str = "Bengaluru Strikers"
    SIMULATOR_INTERVAL_SECONDS: float = 2.5
    INITIAL_PREDICTION_WINDOW_SECONDS: float = 12.0
    OVERS_PER_INNINGS: int = 20

    # AI Provider Adapter
    AI_PROVIDER: str = "mock"  # gemini | groq | mock
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-2.0-flash"
    GROQ_API_KEY: str = ""
    GROQ_MODEL: str = "openai/gpt-oss-20b"
    AI_TIMEOUT_SECONDS: float = 12.0
    AI_COMMENTARY_BATCH_SIZE: int = 4
    AI_COMMENTARY_FLUSH_SECONDS: float = 3.0
    RUN_COMMENTARY_WORKER: bool = True

    @property
    def cors_origins_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def async_database_url(self) -> str:
        """Normalize DATABASE_URL for SQLAlchemy async engine (handles postgres:// and postgresql://)."""
        url = self.DATABASE_URL.strip()
        if url.startswith("postgres://"):
            url = "postgresql+asyncpg://" + url[len("postgres://"):]
        elif url.startswith("postgresql://"):
            url = "postgresql+asyncpg://" + url[len("postgresql://"):]
        # asyncpg uses 'ssl=require' instead of libpq's 'sslmode=require' and rejects 'channel_binding'
        if url.startswith("postgresql+asyncpg://") and "?" in url:
            parts = urlsplit(url)
            query_items = []
            for k, v in parse_qsl(parts.query, keep_blank_values=True):
                if k == "channel_binding":
                    continue
                if k == "sslmode":
                    k = "ssl"
                query_items.append((k, v))
            url = urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(query_items), parts.fragment))
        return url

    @property
    def sync_database_url(self) -> str:
        """
        Normalize sync URL for Alembic migrations.
        Falls back to deriving from DATABASE_URL if DATABASE_SYNC_URL was left at default SQLite.
        """
        sync_raw = self.DATABASE_SYNC_URL.strip()
        async_raw = self.DATABASE_URL.strip()
        default_sqlite = "sqlite:///./krikbuzz_dev.db"
        if (not sync_raw or sync_raw == default_sqlite) and async_raw.startswith(("postgres://", "postgresql")):
            url = async_raw
        else:
            url = sync_raw or async_raw

        if url.startswith("postgres://"):
            url = "postgresql+psycopg://" + url[len("postgres://"):]
        elif url.startswith("postgresql+asyncpg://"):
            url = "postgresql+psycopg://" + url[len("postgresql+asyncpg://"):]
        elif url.startswith("postgresql://"):
            url = "postgresql+psycopg://" + url[len("postgresql://"):]
        return url

    @property
    def is_postgres(self) -> bool:
        return self.async_database_url.startswith("postgresql")

    @property
    def is_production(self) -> bool:
        return self.APP_ENV.strip().lower() == "production"


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
