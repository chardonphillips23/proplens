"""All settings come from environment variables (or a local .env file).

Keeping config in one typed place means a missing or malformed setting
fails loudly at startup instead of halfway through a request.
"""

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://proplens:proplens@localhost:5432/proplens"

    jwt_secret: str = Field(min_length=16)
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 60

    cors_origins: str = "http://localhost:5173"
    login_rate_limit_per_minute: int = 5

    demo_email: str = "demo@proplens.dev"
    demo_password: str = "change-me-demo-password"  # noqa: S105  placeholder; set DEMO_PASSWORD

    email_backend: str = "console"
    email_from: str = "alerts@proplens.dev"

    # Guardrails on search input, so one request can't ask for the whole table.
    max_page_size: int = 50
    max_polygon_points: int = 500
    max_search_area_km2: float = 2500.0

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
