from functools import lru_cache

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    environment: str = "development"
    database_url: str | None = None
    cors_origins: str = "http://localhost:3000"
    llm_provider: str = "openrouter"
    llm_enabled: bool = True
    openrouter_api_key: SecretStr | None = None
    openrouter_model: str = ""
    openrouter_base_url: str = "https://openrouter.ai/api/v1"
    llm_timeout_seconds: float = Field(default=60, gt=0, le=300)
    llm_input_usd_per_million_tokens: float | None = Field(default=None, ge=0)
    llm_output_usd_per_million_tokens: float | None = Field(default=None, ge=0)
    llm_output_token_limit: int = Field(default=256, ge=1, le=2048)
    llm_daily_budget_usd: float = Field(default=5, gt=0, le=5)
    llm_rate_limit_requests: int = Field(default=20, ge=1, le=10000)
    auth_rate_limit_requests: int = Field(default=10, ge=1, le=10000)
    lead_rate_limit_requests: int = Field(default=10, ge=1, le=10000)
    rate_limit_window_seconds: int = Field(default=3600, ge=1, le=86400)
    rate_limit_hash_secret: SecretStr | None = None
    trusted_proxy_ips: str = ""
    resend_api_key: SecretStr | None = None
    resend_from_email: str = ""
    public_app_url: str = "http://localhost:3000"

    model_config = SettingsConfigDict(env_file="../.env", extra="ignore")

    @property
    def allowed_origins(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
