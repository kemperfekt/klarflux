"""Read the alert buffer in Google Drive (ADR-0017).

Credentials come from the environment (Application Default Credentials). In
GitHub Actions they are provided keylessly by Workload Identity Federation.
The Google client libraries are imported lazily so that the rest of Klarflux
and its tests do not depend on them.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from typing import Any

DRIVE_READONLY = "https://www.googleapis.com/auth/drive.readonly"
FOLDER_ID = re.compile(r"^[A-Za-z0-9_-]{10,200}$")


def validate_folder_id(folder_id: str) -> str:
    """Folder IDs are interpolated into a Drive query, so only safe characters pass."""
    if not FOLDER_ID.match(folder_id):
        raise ValueError("invalid folder id")
    return folder_id


def buffer_files(folder_id: str) -> Iterator[bytes]:
    """Yield the content of every file in the buffer folder."""
    import google.auth
    from googleapiclient.discovery import build

    query = f"'{validate_folder_id(folder_id)}' in parents and trashed = false"
    credentials, _ = google.auth.default(scopes=[DRIVE_READONLY])
    service: Any = build("drive", "v3", credentials=credentials, cache_discovery=False)
    page_token: str | None = None
    while True:
        page = (
            service.files()
            .list(q=query, fields="nextPageToken, files(id)", pageSize=100, pageToken=page_token)
            .execute()
        )
        for item in page.get("files", []):
            content: bytes = service.files().get_media(fileId=item["id"]).execute()
            yield content
        page_token = page.get("nextPageToken")
        if not page_token:
            return
