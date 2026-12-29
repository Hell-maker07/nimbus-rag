import json
import os
import shutil
from pathlib import Path
from tempfile import NamedTemporaryFile

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError


DRIVE_SCOPE = "https://www.googleapis.com/auth/drive.readonly"
FOLDER_MIME = "application/vnd.google-apps.folder"
GOOGLE_DOC_MIME = "application/vnd.google-apps.document"
SUPPORTED_TYPES = {
    "application/pdf": "document.pdf",
    "text/plain": "document.txt",
    GOOGLE_DOC_MIME: "document.txt",
}


def connect(token_path: Path):
    credentials = Credentials.from_authorized_user_file(
        str(token_path), scopes=[DRIVE_SCOPE]
    )
    return build("drive", "v3", credentials=credentials, cache_discovery=False)


def iter_files(drive, root_id: str):
    pending = [(root_id, "")]
    while pending:
        folder_id, parent_path = pending.pop()
        page_token = None
        while True:
            page = drive.files().list(
                q=f"'{folder_id}' in parents and trashed = false",
                fields="nextPageToken,files(id,name,mimeType,modifiedTime,webViewLink)",
                pageToken=page_token,
            ).execute()
            for entry in page.get("files", []):
                path = f"{parent_path}/{entry['name']}" if parent_path else entry["name"]
                if entry["mimeType"] == FOLDER_MIME:
                    pending.append((entry["id"], path))
                else:
                    yield entry, path
            page_token = page.get("nextPageToken")
            if not page_token:
                break


def replace_bytes(path: Path, content: bytes):
    with NamedTemporaryFile(dir=path.parent, delete=False) as temp:
        temp_path = Path(temp.name)
        try:
            temp.write(content)
            temp.close()
            os.replace(temp_path, path)
        finally:
            temp_path.unlink(missing_ok=True)


def sync_documents(drive, root_id: str, target: Path) -> dict:
    # Finish the remote listing before deciding which locally stored files were removed.
    entries = list(iter_files(drive, root_id))
    manifest_paths = list(target.glob("*/metadata.json"))
    existing = {
        path.parent.name: json.loads(path.read_text(encoding="utf-8"))
        for path in manifest_paths
    }
    active_ids = set()
    saved = []
    unchanged = []
    skipped = []
    failed = []
    for entry, drive_path in entries:
        mime_type = entry["mimeType"]
        document_id = entry["id"]
        if mime_type not in SUPPORTED_TYPES:
            skipped.append({"path": drive_path, "mime_type": mime_type})
            continue

        active_ids.add(document_id)
        local_dir = target / document_id
        local_name = SUPPORTED_TYPES[mime_type]
        previous = existing.get(document_id)
        if (
            previous
            and entry.get("modifiedTime")
            and previous["modified_time"] == entry["modifiedTime"]
            and previous["mime_type"] == mime_type
            and previous["drive_path"] == drive_path
            and (local_dir / local_name).is_file()
        ):
            unchanged.append(drive_path)
            continue

        try:
            if mime_type == GOOGLE_DOC_MIME:
                data = drive.files().export_media(
                    fileId=document_id, mimeType="text/plain"
                ).execute()
            else:
                data = drive.files().get_media(fileId=document_id).execute()
        except HttpError as error:
            if error.resp.status not in (403, 404):
                raise
            failed.append({"path": drive_path, "status": error.resp.status})
            continue

        local_dir.mkdir(parents=True, exist_ok=True)
        metadata = {
            "doc_id": document_id,
            "file_name": entry["name"],
            "source": "gdrive",
            "drive_path": drive_path,
            "mime_type": mime_type,
            "modified_time": entry.get("modifiedTime"),
            "web_url": entry.get("webViewLink"),
            "content_file": local_name,
        }
        replace_bytes(local_dir / local_name, data)
        replace_bytes(
            local_dir / "metadata.json",
            json.dumps(metadata, ensure_ascii=False, indent=2).encode("utf-8"),
        )
        saved.append({"path": drive_path, "bytes": len(data)})

    removed = []
    for document_id in sorted(existing.keys() - active_ids):
        shutil.rmtree(target / document_id)
        removed.append(existing[document_id]["drive_path"])

    return {
        "saved_count": len(saved),
        "unchanged_count": len(unchanged),
        "removed_count": len(removed),
        "skipped_count": len(skipped),
        "failed_count": len(failed),
        "saved": saved,
        "unchanged": unchanged,
        "removed": removed,
        "skipped": skipped,
        "failed": failed,
    }
