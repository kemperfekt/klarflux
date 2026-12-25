"""Provider-neutral access to AI models (ADR-0021).

Callers hand over a system prompt and a user prompt and get text plus token
counts back. Provider and model are configuration (P6). The default provider
is the Anthropic API with a key from a secret (ADR-0022); Claude on Vertex AI
remains available as an alternative (ADR-0021).
"""

from __future__ import annotations

import importlib
import os
from collections.abc import Callable
from dataclasses import dataclass
from decimal import Decimal
from typing import Any, Protocol

CLOUD_PLATFORM = "https://www.googleapis.com/auth/cloud-platform"
ANTHROPIC_VERSION = "vertex-2023-10-16"
ANTHROPIC_API_URL = "https://api.anthropic.com/v1/messages"
ANTHROPIC_API_VERSION = "2023-06-01"
DEFAULT_MODEL = "claude-haiku-5-5"
REQUEST_TIMEOUT = 300
"""Seconds; a batch with thinking can take longer than two minutes to answer."""
DEFAULT_REGION = "eu"


class ModelError(Exception):
    """The model could not be called or returned no usable answer.

    ``status`` is the HTTP status of a failed call, if there was one; it is
    technical information and may be logged (P8).
    """

    def __init__(self, message: str, status: int | None = None) -> None:
        super().__init__(message)
        self.status = status

    def kind(self, step: str) -> str:
        """Error type of a failed call in a step, such as ``work-model-model-error-529``."""
        kind = f"{step}-model-error"
        return f"{kind}-{self.status}" if self.status else kind


@dataclass(frozen=True)
class Completion:
    text: str
    input_tokens: int
    output_tokens: int
    stop_reason: str = ""


class Model(Protocol):
    """What Klarflux needs from an AI model."""

    @property
    def name(self) -> str: ...

    def complete(self, system: str, prompt: str, max_tokens: int) -> Completion: ...


@dataclass(frozen=True)
class Prices:
    """Prices in EUR per million tokens, from configuration; used to estimate cost."""

    input_eur: Decimal
    output_eur: Decimal

    @classmethod
    def from_env(cls) -> Prices:
        return cls(
            input_eur=Decimal(os.environ.get("KLARFLUX_AI_PRICE_INPUT_EUR", "1.0")),
            output_eur=Decimal(os.environ.get("KLARFLUX_AI_PRICE_OUTPUT_EUR", "5.0")),
        )

    def cost(self, completion: Completion) -> Decimal:
        million = Decimal(1_000_000)
        return (
            Decimal(completion.input_tokens) * self.input_eur
            + Decimal(completion.output_tokens) * self.output_eur
        ) / million


def endpoint(project: str, region: str, model: str) -> str:
    """Vertex AI endpoint for an Anthropic model: global, multi-region or regional."""
    if region == "global":
        host = "aiplatform.googleapis.com"
    elif region in ("eu", "us"):
        host = f"aiplatform.{region}.rep.googleapis.com"
    else:
        host = f"{region}-aiplatform.googleapis.com"
    return (
        f"https://{host}/v1/projects/{project}/locations/{region}"
        f"/publishers/anthropic/models/{model}:rawPredict"
    )


def parse_completion(reply: dict[str, Any]) -> Completion:
    try:
        text = "".join(block["text"] for block in reply["content"] if block.get("type") == "text")
        usage = reply.get("usage", {})
        return Completion(
            text=text,
            input_tokens=int(usage.get("input_tokens", 0)),
            output_tokens=int(usage.get("output_tokens", 0)),
            stop_reason=str(reply.get("stop_reason") or ""),
        )
    except (AttributeError, KeyError, TypeError, ValueError) as error:
        raise ModelError("unexpected reply format") from error


def _completed(send: Callable[[], Any]) -> Completion:
    """Send one model call; whatever goes wrong with it is a ``ModelError``.

    So a timeout or a broken reply costs one batch, not the run and the paid
    answers of the batches before it.
    """
    try:
        response = send()
    except Exception as error:
        raise ModelError("model call failed") from error
    if response.status_code != 200:
        raise ModelError(
            f"model call failed with status {response.status_code}", status=response.status_code
        )
    try:
        reply = response.json()
    except ValueError as error:
        raise ModelError("unexpected reply format") from error
    return parse_completion(reply)


class VertexClaude:
    """Claude on Vertex AI, called over REST with Application Default Credentials."""

    def __init__(self, project: str, region: str = DEFAULT_REGION, model: str = DEFAULT_MODEL):
        self.project = project
        self.region = region
        self.model = model

    @property
    def name(self) -> str:
        return self.model

    @classmethod
    def from_env(cls) -> VertexClaude:
        project = os.environ.get("KLARFLUX_AI_PROJECT") or os.environ.get(
            "GOOGLE_CLOUD_PROJECT", ""
        )
        if not project:
            raise ModelError("no Google Cloud project configured")
        return cls(
            project=project,
            region=os.environ.get("KLARFLUX_AI_REGION", DEFAULT_REGION),
            model=os.environ.get("KLARFLUX_ROLE_FIT_MODEL", DEFAULT_MODEL),
        )

    def complete(self, system: str, prompt: str, max_tokens: int) -> Completion:
        import google.auth
        import google.auth.transport.requests

        # The transport module is untyped; access it through Any.
        transport: Any = google.auth.transport.requests
        body = {
            "anthropic_version": ANTHROPIC_VERSION,
            "max_tokens": max_tokens,
            "system": system,
            "messages": [{"role": "user", "content": prompt}],
        }

        def send() -> Any:
            credentials, _ = google.auth.default(scopes=[CLOUD_PLATFORM])
            url = endpoint(self.project, self.region, self.model)
            session = transport.AuthorizedSession(credentials)
            return session.post(url, json=body, timeout=REQUEST_TIMEOUT)

        return _completed(send)


class AnthropicClaude:
    """Claude through the Anthropic API, authenticated with an API key (ADR-0022)."""

    def __init__(self, api_key: str, model: str = DEFAULT_MODEL) -> None:
        self._api_key = api_key
        self.model = model

    @property
    def name(self) -> str:
        return self.model

    @classmethod
    def from_env(cls) -> AnthropicClaude:
        api_key = os.environ.get("KLARFLUX_ANTHROPIC_API_KEY", "")
        if not api_key:
            raise ModelError("no Anthropic API key configured")
        return cls(api_key, os.environ.get("KLARFLUX_ROLE_FIT_MODEL", DEFAULT_MODEL))

    def complete(self, system: str, prompt: str, max_tokens: int) -> Completion:
        # requests is untyped; access it through Any.
        requests: Any = importlib.import_module("requests")
        headers = {
            "x-api-key": self._api_key,
            "anthropic-version": ANTHROPIC_API_VERSION,
            "content-type": "application/json",
        }
        body = {
            "model": self.model,
            "max_tokens": max_tokens,
            "system": system,
            "messages": [{"role": "user", "content": prompt}],
        }
        return _completed(
            lambda: requests.post(
                ANTHROPIC_API_URL, headers=headers, json=body, timeout=REQUEST_TIMEOUT
            )
        )


def model_from_env() -> Model:
    """The configured model: Anthropic API by default, Vertex AI on request."""
    provider = os.environ.get("KLARFLUX_AI_PROVIDER", "anthropic")
    if provider == "anthropic":
        return AnthropicClaude.from_env()
    if provider == "vertex":
        return VertexClaude.from_env()
    raise ModelError(f"unknown AI provider {provider!r}")
