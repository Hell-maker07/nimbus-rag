# Nimbus RAG

Nimbus RAG uses the Highwatch AI assignment's Nimbus Drive fixtures to answer
questions about company documents. It connects to one Drive folder with OAuth,
indexes the supported documents locally, and returns short answers with source
filenames. All model inference runs on the local machine.

## Demo video

The 18-second silent Terminal recording shows a live Drive re-sync and the
current refund answer of 10 days from delivery, citing `Refund_Policy.pdf`.

[View the recording in this repository](demo/Nimbus-Terminal-Demo.mp4) or
[download it from release v1.0.0](https://github.com/Hell-maker07/nimbus-rag/releases/download/v1.0.0/Nimbus-Terminal-Demo.mp4).

## Setup

Install Python 3.11 or newer, Ollama for obtaining the model files, and
`llama-server` from llama.cpp. From the repository root:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Set up the Drive folder using the supplied ZIP instructions. Upload the contents
of `drive_upload/`, preserve the subfolders, and convert both Word policy files
to native Google Docs. Keep `sync_changes/` outside Drive until the baseline
has been tested.

In Google Cloud, enable the Drive API, configure the OAuth app for testing, add
your Google account as a test user, and create a Desktop OAuth client with the
`drive.readonly` scope. Save its downloaded JSON as `credentials.json`.
Authorize the local connector once:

```bash
python -m connectors.auth
export NIMBUS_DRIVE_FOLDER_ID='<Drive test folder ID>'
export NIMBUS_DRIVE_TOKEN="$PWD/token.json"
```

Credentials, tokens, and generated `data/` are ignored by Git.

## Start the models and API

With Ollama running, download the models and resolve their local GGUF paths:

```bash
ollama pull nomic-embed-text
ollama pull llama3.2:3b
```

In one terminal:

```bash
model_path=$(ollama show --modelfile nomic-embed-text | sed -n 's/^FROM //p')
llama-server --device none -ngl 0 --embeddings --alias nomic-embed-text \
  --host 127.0.0.1 --port 11435 -c 2048 -m "$model_path"
```

In a second terminal:

```bash
model_path=$(ollama show --modelfile llama3.2:3b | sed -n 's/^FROM //p')
llama-server --device none -ngl 0 --jinja --alias llama3.2:3b \
  --host 127.0.0.1 --port 11436 -c 4096 -m "$model_path"
```

In the terminal with the virtual environment and Drive settings:

```bash
python -m uvicorn api.main:app --host 127.0.0.1 --port 8000
```

## API and architecture

| Stage | Implementation |
|---|---|
| Drive ingestion | `connectors/` recursively lists the configured folder, downloads PDF/TXT, and exports native Google Docs to text. It saves originals and metadata by Drive file ID. |
| Processing | `processing/` normalizes text, reads UTF-8 with a Latin-1 fallback, and prefers sentence or paragraph boundaries in chunks of up to 180 words with 25 words of overlap. Each chunk has `doc_id`, `file_name`, and `source=gdrive`. |
| Embeddings and storage | `embedding/` calls the local embedding server in batches of up to 16. `search/` keeps normalized vectors, chunk text, and metadata together in one on-disk FAISS bundle. |
| Q&A | `api/` retrieves up to four eligible chunks by cosine similarity and drops hits more than 0.10 below the best eligible match, passes them to the local chat model as reference text, and returns the answer and filenames cited by the model. |

```bash
curl -fsS -X POST http://127.0.0.1:8000/sync-drive

curl -fsS http://127.0.0.1:8000/ask \
  -H 'Content-Type: application/json' \
  -d '{"query":"What is our refund policy?"}'
```

The first sync should save 15 supported files and skip the PNG. Four saved files
produce no chunks: the empty TXT and the corrupt, locked, and scanned PDFs.
The original fixtures produced 36 chunks from 11 documents. The refund answer
uses the 14-day window and cites `Refund_Policy.pdf`. See
[Sample queries and outputs](docs/sample-queries.md).

## Run the ZIP's sync-change test

After the baseline works, apply the exact changes in
`sync_changes/INSTRUCTIONS.txt`: replace the refund PDF via Manage versions,
rename the security SOP, and trash the Leave Policy Google Doc. Call
`POST /sync-drive` again. The same refund question should now return 10 days,
the SOP citation should show `SOP-SEC-014.txt`, and the deleted Leave Policy
should no longer be indexed.

Sync reuses unchanged downloads by Drive ID, modification time, and path. Files
missing from a completed listing are removed from the local snapshot. The index
reuses embeddings when chunk text is unchanged. In the demo folder, ordinary
queries exclude `Archive/` and all queries exclude `Restricted/` from model
context. This folder rule is a local demo convention, not per-user Drive
permission enforcement. The API is designed to bind to localhost.

The processor preserves numeric table rows from native Google Docs text exports and removes the explicit AI-directed instruction in the supplied supplier email while preserving its schedule. Citation checks compare the generated answer with its retrieved passages.

OCR, password recovery, and public deployment are outside this submission.
