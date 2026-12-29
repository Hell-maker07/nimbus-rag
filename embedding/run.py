import json
from pathlib import Path

import numpy as np

from embedding.model import MODEL, embed
from search.faiss_index import load_index, save_index


ROOT = Path(__file__).resolve().parents[1]


def build_embeddings(chunk_path: Path, index_path: Path) -> dict:
    chunks = [
        json.loads(line)
        for line in chunk_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    if not chunks:
        index_path.unlink(missing_ok=True)
        return {"indexed_count": 0, "embedded_count": 0, "reused_count": 0}

    cached = {}
    if index_path.is_file():
        old_index, metadata = load_index(index_path)
        if metadata["model"] == MODEL:
            cached = {
                chunk["chunk_text"]: old_index.reconstruct(position)
                for position, chunk in enumerate(metadata["chunks"])
            }

    unique_texts = dict.fromkeys(chunk["chunk_text"] for chunk in chunks)
    missing = [text for text in unique_texts if text not in cached]
    if missing:
        cached.update(zip(missing, embed(missing), strict=True))
    vectors = np.stack([cached[chunk["chunk_text"]] for chunk in chunks])
    save_index(index_path, vectors, chunks, MODEL)
    return {
        "indexed_count": len(chunks),
        "embedded_count": len(missing),
        "reused_count": len(unique_texts) - len(missing),
        "dimensions": vectors.shape[1],
    }


if __name__ == "__main__":
    summary = build_embeddings(ROOT / "data/chunks.jsonl", ROOT / "data/faiss_index.zip")
    print(json.dumps(summary, indent=2))
