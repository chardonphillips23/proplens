"""All settings come from environment variables (or a local .env file).

Keeping config in one typed place means a missing or malformed setting
fails loudly at startup instead of halfway through a request.
"""

from functools import lru_cache
from urllib.parse import quote_plus

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://proplens:proplens@localhost:5432/proplens"

    # On AWS the database password lives in Secrets Manager and ECS injects it as DB_PASSWORD.
    # When DB_HOST is set, DATABASE_URL is built from these parts (password URL-encoded, TLS required).
    db_host: str | None = None
    db_port: int = 5432
    db_name: str = "proplens"
    db_user: str = "proplens"
    db_password: str | None = None

    # Path prefix for every route. Empty locally; "/api" on AWS, where CloudFront sends /api/* to the
    # load balancer and everything else to the website bucket, so browser and API share one origin.
    api_prefix: str = ""

    jwt_secret: str = Field(min_length=16)
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 60

    cors_origins: str = "http://localhost:5173"
    login_rate_limit_per_minute: int = 5
    # On AWS: "cloudfront-viewer-address". Leave empty anywhere a client could set the header itself.
    client_ip_header: str | None = None

    # One-click demo sign-in for reviewers. Off unless explicitly enabled.
    demo_login_enabled: bool = False
    demo_email: str = "demo@proplens.dev"
    demo_password: str = "change-me-demo-password"  # noqa: S105  placeholder; set DEMO_PASSWORD

    email_backend: str = "console"  # "console" or "ses"
    email_from: str = "alerts@proplens.dev"
    aws_region: str = "us-east-1"

    # Deal Scout AI agent. "auto" uses Claude when ANTHROPIC_API_KEY is set, otherwise the free mock.
    agent_provider: str = "auto"  # auto | anthropic | mock
    anthropic_api_key: str | None = None
    agent_model: str = "claude-haiku-5-5"
    agent_max_steps: int = 8  # model turns per run, so a confused agent can't loop forever
    agent_max_tokens_per_run: int = 60_000
    agent_daily_token_budget: int = 400_000  # across all users; runs stop for the day once spent
    agent_manual_runs_per_user_per_day: int = 3
    agent_scout_interval_hours: int = 24  # how often the scheduled run revisits each saved search

    # Guardrails on search input, so one request can't ask for the whole table.
    max_page_size: int = 50
    max_polygon_points: int = 500
    max_search_area_km2: float = 2500.0

    @model_validator(mode="after")
    def _build_database_url(self) -> "Settings":
        if self.db_host:
            if not self.db_password:
                raise ValueError("DB_PASSWORD is required when DB_HOST is set")
            self.database_url = (
                f"postgresql+psycopg://{quote_plus(self.db_user)}:{quote_plus(self.db_password)}"
                f"@{self.db_host}:{self.db_port}/{self.db_name}?sslmode=require"
            )
        return self

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
