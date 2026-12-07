import sys
from decimal import Decimal

import pytest

from klarflux.ai import (
    AnthropicClaude,
    Completion,
    ModelError,
    Prices,
    VertexClaude,
    endpoint,
    model_from_env,
    parse_completion,
)


def test_endpoint_hosts_by_region() -> None:
    assert endpoint("p", "eu", "m").startswith(
        "https://aiplatform.eu.rep.googleapis.com/v1/projects/p/locations/eu/"
    )
    assert endpoint("p", "global", "m").startswith("https://aiplatform.googleapis.com/")
    assert endpoint("p", "europe-west1", "m").startswith(
        "https://europe-west1-aiplatform.googleapis.com/"
    )
    assert endpoint("p", "eu", "m").endswith("/publishers/anthropic/models/m:rawPredict")


def test_parse_completion_joins_text_and_reads_usage() -> None:
    reply = {
        "content": [{"type": "text", "text": "a"}, {"type": "text", "text": "b"}],
        "usage": {"input_tokens": 10, "output_tokens": 3},
        "stop_reason": "end_turn",
    }
    assert parse_completion(reply) == Completion("ab", 10, 3, "end_turn")


def test_parse_completion_rejects_unexpected_format() -> None:
    with pytest.raises(ModelError):
        parse_completion({"error": "x"})


def test_cost_is_estimated_per_million_tokens() -> None:
    prices = Prices(input_eur=Decimal("1.0"), output_eur=Decimal("5.0"))
    assert prices.cost(Completion("", 1_000_000, 200_000)) == Decimal("2.0")


def test_missing_project_is_reported(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("KLARFLUX_AI_PROJECT", raising=False)
    monkeypatch.delenv("GOOGLE_CLOUD_PROJECT", raising=False)
    with pytest.raises(ModelError):
        VertexClaude.from_env()


def test_configuration_comes_from_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GOOGLE_CLOUD_PROJECT", "example-project")
    monkeypatch.setenv("KLARFLUX_AI_REGION", "global")
    model = VertexClaude.from_env()
    assert (model.project, model.region, model.name) == (
        "example-project",
        "global",
        "claude-haiku-5-5",
    )


def test_model_error_kind_names_step_and_status() -> None:
    assert ModelError("x", status=404).kind("role-fit") == "role-fit-model-error-404"
    assert ModelError("x").kind("role-fit") == "role-fit-model-error"
    assert ModelError("x", status=529).kind("work-model") == "work-model-model-error-529"
    assert ModelError("x").kind("role-names") == "role-names-model-error"
    assert ModelError("x", status=400).kind("must-have") == "must-have-model-error-400"


class FakeResponse:
    def __init__(self, status: int, body: dict[str, object]) -> None:
        self.status_code = status
        self._body = body

    def json(self) -> dict[str, object]:
        return self._body


class FakeRequests:
    def __init__(self, response: FakeResponse) -> None:
        self.response = response
        self.calls: list[dict[str, object]] = []

    def post(self, url: str, **kwargs: object) -> FakeResponse:
        self.calls.append({"url": url, **kwargs})
        return self.response


def test_anthropic_api_call_sends_key_and_reads_reply(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = FakeRequests(
        FakeResponse(
            200,
            {
                "content": [{"type": "text", "text": "OK"}],
                "usage": {"input_tokens": 5, "output_tokens": 1},
            },
        )
    )
    monkeypatch.setitem(sys.modules, "requests", fake)
    completion = AnthropicClaude("synthetic-key").complete("system", "prompt", 10)
    assert completion == Completion("OK", 5, 1)
    call = fake.calls[0]
    assert call["url"] == "https://api.anthropic.com/v1/messages"
    assert call["headers"]["x-api-key"] == "synthetic-key"  # type: ignore[index]
    assert call["json"]["model"] == "claude-haiku-5-5"  # type: ignore[index]


def test_anthropic_api_error_carries_status(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(sys.modules, "requests", FakeRequests(FakeResponse(401, {})))
    with pytest.raises(ModelError) as raised:
        AnthropicClaude("synthetic-key").complete("system", "prompt", 10)
    assert raised.value.status == 401


def test_provider_is_chosen_by_configuration(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("KLARFLUX_AI_PROVIDER", raising=False)
    monkeypatch.delenv("KLARFLUX_ANTHROPIC_API_KEY", raising=False)
    with pytest.raises(ModelError):
        model_from_env()
    monkeypatch.setenv("KLARFLUX_ANTHROPIC_API_KEY", "synthetic-key")
    assert isinstance(model_from_env(), AnthropicClaude)
    monkeypatch.setenv("KLARFLUX_AI_PROVIDER", "vertex")
    monkeypatch.setenv("GOOGLE_CLOUD_PROJECT", "example-project")
    assert isinstance(model_from_env(), VertexClaude)
    monkeypatch.setenv("KLARFLUX_AI_PROVIDER", "other")
    with pytest.raises(ModelError):
        model_from_env()
