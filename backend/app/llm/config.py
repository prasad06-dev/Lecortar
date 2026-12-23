from dataclasses import dataclass, field

from app.core.config import Settings


@dataclass(frozen=True)
class OpenRouterConfig:
    enabled: bool
    provider: str
    api_key: str | None = field(repr=False)
    model: str
    base_url: str
    timeout_seconds: float
    max_output_tokens: int = 256

    @property
    def chat_completions_url(self) -> str:
        return f"{self.base_url.rstrip('/')}/chat/completions"


def openrouter_config(settings: Settings) -> OpenRouterConfig:
    return OpenRouterConfig(
        enabled=settings.llm_enabled,
        provider=settings.llm_provider,
        api_key=(
            settings.openrouter_api_key.get_secret_value() if settings.openrouter_api_key else None
        ),
        model=settings.openrouter_model,
        base_url=settings.openrouter_base_url,
        timeout_seconds=settings.llm_timeout_seconds,
        max_output_tokens=settings.llm_output_token_limit,
    )
