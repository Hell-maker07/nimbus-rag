import json
from urllib.request import Request, urlopen

import numpy as np


MODEL = "nomic-embed-text"
EMBED_URL = "http://127.0.0.1:11435/v1/embeddings"
BATCH_SIZE = 16


def embed(texts: list[str], *, query: bool = False) -> np.ndarray:
    prefix = "search_query: " if query else "search_document: "
    batches = []
    for start in range(0, len(texts), BATCH_SIZE):
        batch = texts[start:start + BATCH_SIZE]
        payload = {
            "model": MODEL,
            "input": [prefix + text for text in batch],
        }
        request = Request(
            EMBED_URL,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        with urlopen(request, timeout=120) as response:
            items = sorted(json.load(response)["data"], key=lambda item: item["index"])
            values = np.asarray([item["embedding"] for item in items], dtype=np.float32)
        if values.ndim != 2 or len(values) != len(batch) or not np.isfinite(values).all():
            raise ValueError("The embedding server returned invalid embeddings.")
        batches.append(values)

    vectors = np.ascontiguousarray(np.concatenate(batches))
    norms = np.linalg.norm(vectors, axis=1, keepdims=True)
    if np.any(norms == 0):
        raise ValueError("The embedding server returned a zero-length embedding.")
    return vectors / norms
