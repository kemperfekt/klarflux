from decimal import Decimal

import pytest

from klarflux.ai import Completion, ModelError, Prices, VertexClaude, endpoint, parse_completion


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
    }
    assert parse_completion(reply) == Completion("ab", 10, 3)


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


def test_model_error_kind_includes_status() -> None:
    assert ModelError("x", status=404).kind == "role-fit-model-error-404"
    assert ModelError("x").kind == "role-fit-model-error"
