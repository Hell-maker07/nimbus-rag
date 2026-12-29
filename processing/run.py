import json
from pathlib import Path

from connectors.google_drive import replace_bytes
from processing.documents import UnprocessableDocument, chunk_text, extract_text


ROOT = Path(__file__).resolve().parents[1]


def process_documents(source: Path, output: Path) -> dict:
    manifests = sorted(source.glob("*/metadata.json"))
    if not source.is_dir():
        raise ValueError("No saved Drive documents found. Run POST /sync-drive first.")

    records = []
    documents = []
    skipped = []
    for manifest in manifests:
        metadata = json.loads(manifest.read_text(encoding="utf-8"))
        try:
            text = extract_text(manifest.parent / metadata["content_file"], metadata["mime_type"])
        except UnprocessableDocument as error:
            skipped.append({"path": metadata["drive_path"], "reason": str(error)})
            continue

        chunks = list(chunk_text(text))
        for position, chunk in enumerate(chunks, start=1):
            records.append({
                "chunk_id": f"{metadata['doc_id']}:{position}",
                "chunk_text": chunk,
                "doc_id": metadata["doc_id"],
                "file_name": metadata["file_name"],
                "source": metadata["source"],
                "drive_path": metadata["drive_path"],
            })
        documents.append({"path": metadata["drive_path"], "chunks": len(chunks)})

    output.parent.mkdir(parents=True, exist_ok=True)
    payload = "".join(json.dumps(record, ensure_ascii=False) + "\n" for record in records)
    replace_bytes(output, payload.encode("utf-8"))
    return {
        "processed_count": len(documents),
        "skipped_count": len(skipped),
        "chunk_count": len(records),
        "processed": sorted(documents, key=lambda record: record["path"]),
        "skipped": sorted(skipped, key=lambda record: record["path"]),
    }


if __name__ == "__main__":
    summary = process_documents(ROOT / "data" / "gdrive", ROOT / "data" / "chunks.jsonl")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
