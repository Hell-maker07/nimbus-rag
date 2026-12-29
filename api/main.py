import os
import re
from pathlib import Path
from threading import Lock
from urllib.error import URLError

from fastapi import FastAPI, HTTPException
from google.auth.exceptions import GoogleAuthError
from googleapiclient.errors import HttpError
from httplib2 import HttpLib2Error
from pydantic import BaseModel, Field

from connectors.google_drive import connect, sync_documents
from embedding.run import build_embeddings
from processing.run import process_documents
from search.answers import answer_question


app = FastAPI(title="Nimbus RAG")
PROJECT_ROOT = Path(__file__).resolve().parents[1]
sync_lock = Lock()


@app.post("/sync-drive")
def sync_drive():
    folder_id = os.environ.get("NIMBUS_DRIVE_FOLDER_ID", "")
    token = Path(os.environ.get("NIMBUS_DRIVE_TOKEN", PROJECT_ROOT / "token.json"))
    if not re.fullmatch(r"[A-Za-z0-9_-]+", folder_id):
        raise HTTPException(503, "Set NIMBUS_DRIVE_FOLDER_ID to the test folder ID.")
    if not token.is_file():
        raise HTTPException(503, "Set NIMBUS_DRIVE_TOKEN to the local OAuth token file.")

    try:
        with sync_lock:
            data = PROJECT_ROOT / "data"
            raw_documents = data / "gdrive"
            raw_documents.mkdir(parents=True, exist_ok=True)
            index_path = data / "faiss_index.zip"
            sync = sync_documents(connect(token), folder_id, raw_documents)
            try:
                processing = process_documents(raw_documents, data / "chunks.jsonl")
                indexing = build_embeddings(data / "chunks.jsonl", index_path)
            except (OSError, ValueError, RuntimeError):
                index_path.unlink(missing_ok=True)
                raise HTTPException(502, "Drive sync finished, but the search index could not be rebuilt.") from None
            return {**sync, "processing": processing, "indexing": indexing}
    except (GoogleAuthError, ValueError):
        raise HTTPException(503, "Google Drive authorization failed.") from None
    except (HttpError, HttpLib2Error, OSError):
        raise HTTPException(502, "Could not complete the Google Drive sync.") from None


class AskRequest(BaseModel):
    query: str = Field(min_length=1, max_length=1000)


@app.post("/ask")
def ask(request: AskRequest):
    query = request.query.strip()
    if not query:
        raise HTTPException(422, "Enter a question.")
    index_path = PROJECT_ROOT / "data" / "faiss_index.zip"
    if not index_path.is_file():
        raise HTTPException(503, "Build the FAISS index before asking a question.")
    try:
        return answer_question(query, index_path)
    except (URLError, TimeoutError):
        raise HTTPException(503, "The local model server is unavailable.") from None
    except (ValueError, KeyError, IndexError, RuntimeError):
        raise HTTPException(502, "Could not generate an answer from the local index.") from None
