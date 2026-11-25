"""Entry point: extract postings from the alert buffer and log counts only.

Usage: ``python -m klarflux.extract_alerts`` with ``KLARFLUX_BUFFER_FOLDER_ID``
set. Nothing is written yet (#6); deduplication against known postings and
writing to the sheet follow in #8 and #10.
"""

from __future__ import annotations

import os
import sys

from klarflux.alerts import Extraction, extract
from klarflux.google_drive import buffer_files
from klarflux.logging import log_event


def report(result: Extraction) -> None:
    log_event(
        "alerts.extract",
        files=result.files,
        postings=len(result.postings),
        duplicates=result.duplicates,
        unsupported=result.unsupported,
        errors=sum(result.errors.values()),
        **{f"error_{kind}": count for kind, count in sorted(result.errors.items())},
    )


def main() -> int:
    folder_id = os.environ.get("KLARFLUX_BUFFER_FOLDER_ID", "")
    if not folder_id:
        log_event("alerts.extract.config_missing")
        return 1
    report(extract(buffer_files(folder_id)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
