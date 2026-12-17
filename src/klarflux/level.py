"""Level and forward deployed rules from the title (spec *Finding postings*, behaviours 4, 5).

Both rules are deterministic, so they are code, not prompt (P4).

- **Level (behaviour 4).** A technical role with a seniority marker in the
  title (Senior, Lead, Staff, Principal) does not fit. *Technical* is the
  definition the candidate's decision of 2026-12-17 was measured with: the
  title names an engineer, developer or architect (German: Entwickler,
  Architekt), but not a sales or solutions engineer and not a solutions
  architect, which are customer-facing roles. Non-technical senior roles are
  left to role fit as before.
- **Forward deployed (behaviour 5).** A forward deployed role is shown only
  once its text has been checked; without a text it waits.
"""

from __future__ import annotations

import re

LEVEL_REASON = (
    "Technical role with a seniority marker in the title (Senior, Lead, Staff, Principal)."
)
WAITING_REASON = "Forward deployed role without posting text; waits until a text is found."

_SENIORITY = re.compile(r"(?<![\w-])(senior|sr\.?|lead|staff|principal)(?![\w-])", re.IGNORECASE)
_TECHNICAL = re.compile(
    r"(?<![\w-])(engineer|developer|architect)s?(?![\w-])|entwickler|architekt",
    re.IGNORECASE,
)
_CUSTOMER_FACING = re.compile(
    r"(?<![\w-])(sales|pre-?sales|solutions?)[\s-]+(engineer|architect)"
    r"|lösungsarchitekt|vertriebsingenieur",
    re.IGNORECASE,
)
_FORWARD_DEPLOYED = re.compile(r"forward[\s-]+deployed", re.IGNORECASE)


def is_technical(title: str) -> bool:
    """Whether the title names a technical role in the sense of the level rule."""
    return bool(_TECHNICAL.search(_CUSTOMER_FACING.sub(" ", title)))


def senior_technical(title: str) -> bool:
    """A technical role with Senior, Lead, Staff or Principal in the title (behaviour 4)."""
    return bool(_SENIORITY.search(title)) and is_technical(title)


def forward_deployed(title: str) -> bool:
    return bool(_FORWARD_DEPLOYED.search(title))
