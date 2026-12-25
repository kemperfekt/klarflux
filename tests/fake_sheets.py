"""In-memory stand-in for the Google Sheets API, for tests without network."""

from __future__ import annotations

from collections.abc import Sequence


class FakeSheetsApi:
    def __init__(self) -> None:
        self.data: dict[str, list[list[str | int | float]]] = {}
        self.ids: dict[str, int] = {}
        self.protected: dict[int, str] = {}
        self.appends = 0

    def tabs(self) -> dict[str, int]:
        return dict(self.ids)

    def add_tab(self, title: str) -> int:
        self.ids[title] = max(self.ids.values(), default=0) + 1
        self.data[title] = []
        return self.ids[title]

    def delete_tab(self, sheet_id: int) -> None:
        title = next(t for t, i in self.ids.items() if i == sheet_id)
        del self.ids[title]
        self.data.pop(title, None)

    def read(self, tab: str) -> list[list[str]]:
        """Like the real API: unformatted numbers, turned into text by the reader."""
        return [[str(cell) for cell in row] for row in self.data.get(tab, [])]

    def append(self, tab: str, rows: Sequence[Sequence[str | int | float]]) -> None:
        self.appends += 1
        self.data.setdefault(tab, []).extend(list(row) for row in rows)

    def write_header(self, tab: str, header: list[str]) -> None:
        rows = self.data.setdefault(tab, [])
        if rows:
            rows[0] = list(header)
        else:
            rows.append(list(header))

    def replace_rows(self, tab: str, rows: Sequence[Sequence[str | int | float]]) -> None:
        self.data.setdefault(tab, [])[1:] = [list(row) for row in rows]

    def protected_tabs(self) -> set[int]:
        return set(self.protected)

    def protect(self, sheet_id: int, description: str) -> None:
        self.protected[sheet_id] = description
