"""Reading the JSON answer array of a model step, also when the answer was cut off.

A batch answer that hits the output limit ends in the middle of an entry. Without
help it cannot be parsed at all and every posting of the batch is lost, although
most entries were complete. The complete entries before the cut are kept; the
cut-off entry and everything after it are left out (rc.2).
"""

from __future__ import annotations

import json
import re

_ARRAY = re.compile(r"\[.*\]", re.DOTALL)
_FIRST_ENTRY = re.compile(r"\[\s*(?=\{)")
_SEPARATOR = re.compile(r"\s*,?\s*")


def answer_items(text: str) -> list[object] | None:
    """The items of the answer array, or ``None`` where there is no array.

    A whole array is read as it is. Otherwise the entries are read one by one
    from the first ``[{`` until the first one that is not complete JSON.
    """
    match = _ARRAY.search(text)
    if match:
        try:
            items = json.loads(match.group(0))
        except json.JSONDecodeError:
            pass
        else:
            return items if isinstance(items, list) else None
    start = _FIRST_ENTRY.search(text)
    if not start:
        return None
    decoder = json.JSONDecoder()
    items = []
    position = start.end()
    while position < len(text):
        try:
            item, position = decoder.raw_decode(text, position)
        except json.JSONDecodeError:
            break
        items.append(item)
        separator = _SEPARATOR.match(text, position)
        position = separator.end() if separator else position
    return items or None
