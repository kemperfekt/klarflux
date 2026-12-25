"""Read the alert buffer in Google Drive (ADR-0017).

Credentials come from the environment (Application Default Credentials). In
GitHub Actions they are provided keylessly by Workload Identity Federation.
The Google client libraries are imported lazily so that the rest of Klarflux
and its tests do not depend on them.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Any

DRIVE_READONLY = "https://www.googleapis.com/auth/drive.readonly"
READ_RETRIES = 3
FOLDER_ID = re.compile(r"^[A-Za-z0-9_-]{10,200}$")


def validate_folder_id(folder_id: str) -> str:
    """Drive IDs are interpolated into requests and queries, so only safe characters pass."""
    if not FOLDER_ID.match(folder_id):
        raise ValueError("invalid folder id")
    return folder_id


def buffer_files(folder_id: str) -> Iterator[bytes]:
    """Yield the content of every file in the buffer folder.

    A file that cannot be read is yielded empty, so that it is counted as an
    invalid record and the other files are still read; the next run reads it again.
    """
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
            try:
                request = service.files().get_media(fileId=item["id"])
                content: bytes = request.execute(num_retries=READ_RETRIES)
            except Exception:
                content = b""
            yield content
        page_token = page.get("nextPageToken")
        if not page_token:
            return


@dataclass(frozen=True)
class Document:
    text: str
    version: str


def read_document(document_id: str) -> Document:
    """Read a Google Doc as plain text, with its last modification time as version."""
    import google.auth
    from googleapiclient.discovery import build

    credentials, _ = google.auth.default(scopes=[DRIVE_READONLY])
    service: Any = build("drive", "v3", credentials=credentials, cache_discovery=False)
    file_id = validate_folder_id(document_id)
    meta = service.files().get(fileId=file_id, fields="modifiedTime").execute()
    content: bytes = service.files().export(fileId=file_id, mimeType="text/plain").execute()
    return Document(text=content.decode("utf-8"), version=str(meta["modifiedTime"]))
