import json
from pathlib import Path
from zipfile import ZipFile

import faiss
import numpy as np


def save_index(path: Path, vectors: np.ndarray, chunks: list[dict], model: str):
    index = faiss.IndexFlatIP(vectors.shape[1])
    index.add(vectors)
    temporary_path = path.with_suffix(".tmp")
    try:
        with ZipFile(temporary_path, "w") as bundle:
            bundle.writestr("index.faiss", faiss.serialize_index(index).tobytes())
            bundle.writestr(
                "metadata.json",
                json.dumps({"model": model, "chunks": chunks}, ensure_ascii=False),
            )
        temporary_path.replace(path)
    finally:
        temporary_path.unlink(missing_ok=True)


def load_index(path: Path):
    with ZipFile(path) as bundle:
        metadata = json.loads(bundle.read("metadata.json"))
        vectors = np.frombuffer(bundle.read("index.faiss"), dtype=np.uint8)
    index = faiss.deserialize_index(vectors)
    if index.ntotal != len(metadata["chunks"]):
        raise ValueError("The FAISS index and chunk metadata are out of sync.")
    return index, metadata


def retrieve(index, chunks: list[dict], query_vector: np.ndarray, top_k: int = 4):
    scores, ids = index.search(query_vector, min(top_k, index.ntotal))
    return [
        {**chunks[int(chunk_index)], "score": float(score)}
        for score, chunk_index in zip(scores[0], ids[0])
        if chunk_index >= 0
    ]
