"""The sheet contract document and the models must agree."""

import re
from pathlib import Path

import pytest
from pydantic import BaseModel

from klarflux.models import Posting, PostingVerdict, ReviewItem, RoleFitResult, Rule, Run, Source

CONTRACT = Path(__file__).resolve().parent.parent / "docs" / "sheet-contract.md"
TABS: dict[str, type[BaseModel]] = {
    "sources": Source,
    "rules": Rule,
    "postings": Posting,
    "review_queue": ReviewItem,
    "runs": Run,
    "role_fit": RoleFitResult,
    "verdicts": PostingVerdict,
}


def documented_columns(tab: str) -> list[tuple[str, bool]]:
    text = CONTRACT.read_text(encoding="utf-8")
    section = text.split(f"### `{tab}`\n", 1)[1].split("\n### ", 1)[0]
    rows = re.findall(r"^\| `([a-z_]+)` \| (yes|no) \|", section, flags=re.MULTILINE)
    return [(name, required == "yes") for name, required in rows]


@pytest.mark.parametrize("tab", TABS)
def test_columns_match_model_fields(tab: str) -> None:
    fields = list(TABS[tab].model_fields)
    assert [name for name, _ in documented_columns(tab)] == fields


@pytest.mark.parametrize("tab", TABS)
def test_optional_columns_have_defaults(tab: str) -> None:
    model = TABS[tab]
    for name, required in documented_columns(tab):
        if not required:
            assert not model.model_fields[name].is_required(), name


def test_every_tab_has_an_owner_row() -> None:
    text = CONTRACT.read_text(encoding="utf-8")
    for tab, model in TABS.items():
        assert re.search(rf"^\| `{tab}` \| .+ \| `{model.__name__}` \|", text, re.MULTILINE)
