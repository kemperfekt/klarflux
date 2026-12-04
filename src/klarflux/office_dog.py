"""Office dog signal in posting texts (#206).

Some employers say in their postings that employees may bring their dog to
the office. For a candidate with a dog, this can make a hybrid role further
away workable. Whether a posting says so is found by a fixed word list in
German and English, in code rather than by a model (P4): the same text always
gives the same result, at no cost.

Only a mention is detected. A posting that says nothing about dogs is *not
mentioned*, not *not allowed*: postings almost never say that dogs are not
welcome. A mention directly preceded by a negation ("keine Hunde im Büro",
"no dogs in the office") does not count. Without a text, nothing can be said.
"""

from __future__ import annotations

import re

PATTERNS = (
    r"b(?:ü|ue)ro-?hund",
    r"office[- ]?dogs?",
    r"dog[- ]friendly",
    r"hundefreundlich",
    r"hunde?\s+(?:mit\s+)?(?:im|ins|in\s+das|in\s+die)\s+(?:b(?:ü|ue)ro|office)",
    r"hunde?\s+am\s+arbeitsplatz",
    r"hunde?\s+(?:sind\s+)?(?:bei\s+uns\s+)?(?:herzlich\s+)?willkommen",
    r"dogs?\s+(?:are\s+)?(?:always\s+)?welcome",
    r"dogs?\s+(?:allowed|permitted)\s+(?:in|at)\s+(?:the|our)\s+office",
    r"dogs?\s+(?:in|at|to)\s+(?:the|our)\s+office",
    r"bring\s+(?:your|their)\s+dogs?",
)
SIGNAL = re.compile("|".join(PATTERNS), re.IGNORECASE)
NEGATION = re.compile(r"(?:\bkeine?|\bno|\bnot)\s*$", re.IGNORECASE)
LOOKBACK = 12


def mentions_office_dog(text: str | None) -> bool | None:
    """Whether a posting text says dogs may come to the office; ``None`` without text."""
    if not text or not text.strip():
        return None
    for match in SIGNAL.finditer(text):
        before = text[max(0, match.start() - LOOKBACK) : match.start()]
        if not NEGATION.search(before):
            return True
    return False
