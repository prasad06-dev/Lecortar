import json
from typing import Any, TypeVar

import httpx
from pydantic import BaseModel, ValidationError

from app.llm.config import OpenRouterConfig
from app.llm.schemas import RankingResponse


class OpenRouterError(Exception):
    """Safe provider failure; deliberately excludes response bodies and credentials."""

    def __init__(self, message: str, *, definitely_not_processed: bool = False):
        super().__init__(message)
        self.definitely_not_processed = definitely_not_processed


ResponseModel = TypeVar("ResponseModel", bound=BaseModel)


class OpenRouterClient:
    def __init__(self, config: OpenRouterConfig):
        self.config = config
        self.last_cost_usd: float | None = None

    def rank(self, messages: list[dict[str, str]]) -> RankingResponse:
        return self.complete(messages, RankingResponse, "recommendation_ranking")

    def complete(
        self,
        messages: list[dict[str, str]],
        response_model: type[ResponseModel],
        schema_name: str,
    ) -> ResponseModel:
        if not self.config.api_key:
            raise OpenRouterError("OpenRouter API key is not configured")
        if not self.config.model.strip():
            raise OpenRouterError("OpenRouter model is not configured")
        if self.config.timeout_seconds <= 0:
            raise OpenRouterError("LLM timeout must be greater than zero")

        try:
            response = httpx.post(
                self.config.chat_completions_url,
                headers={
                    "Authorization": f"Bearer {self.config.api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": self.config.model,
                    "messages": messages,
                    "max_tokens": self.config.max_output_tokens,
                    "temperature": 0,
                    "stream": False,
                    "provider": {"require_parameters": True},
                    "response_format": {
                        "type": "json_schema",
                        "json_schema": {
                            "name": schema_name,
                            "strict": True,
                            "schema": response_model.model_json_schema(),
                        },
                    },
                },
                timeout=self.config.timeout_seconds,
            )
        except httpx.TimeoutException as exc:
            raise OpenRouterError("OpenRouter request timed out") from exc
        except (httpx.HTTPError, ValueError) as exc:
            raise OpenRouterError("OpenRouter request failed") from exc

        if response.status_code >= 400:
            status = response.status_code
            raise OpenRouterError(
                f"OpenRouter returned HTTP {status}",
                # These statuses establish rejection before inference. Timeouts,
                # server errors, and other statuses remain ambiguous.
                definitely_not_processed=status in {400, 401, 403, 404, 422, 429},
            )
        try:
            body: dict[str, Any] = response.json()
            usage = body.get("usage") or {}
            cost = usage.get("cost")
            self.last_cost_usd = float(cost) if cost is not None else None
            message = body["choices"][0]["message"]
            content = message.get("content")
            if isinstance(content, str):
                parsed = json.loads(content)
            elif content is None and isinstance(message.get("parsed"), dict):
                parsed = message["parsed"]
            else:
                raise ValueError("unsupported assistant content")
            return response_model.model_validate(parsed)
        except (KeyError, IndexError, TypeError, ValueError, ValidationError) as exc:
            raise OpenRouterError("OpenRouter returned an invalid structured ranking") from exc
