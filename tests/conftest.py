from collections.abc import Iterator

import pytest


@pytest.fixture(autouse=True)
def no_step_summary(monkeypatch: pytest.MonkeyPatch) -> None:
    """Keep tests from writing into the summary of the CI job that runs them."""
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)


@pytest.fixture(autouse=True)
def fresh_run_limits() -> Iterator[None]:
    """Each test starts without a run's fetch time limit or shared AI budget."""
    from klarflux.budget import BUDGET
    from klarflux.fetching import DEADLINE

    yield
    BUDGET.stop()
    DEADLINE.stop()


@pytest.fixture(autouse=True)
def no_network(monkeypatch: pytest.MonkeyPatch) -> None:
    """Keep the real fetcher off the network; tests that need answers patch it."""
    import urllib.error

    from klarflux import fetching

    def offline(*args: object, **kwargs: object) -> object:
        raise urllib.error.URLError("offline in tests")

    monkeypatch.setattr(fetching.OPENER, "open", offline)
