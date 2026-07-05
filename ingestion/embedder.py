"""Sync Jina embedding client for ingestion (passage mode), batched."""
import httpx

from ingestion.config import IngestConfig

JINA_URL = "https://api.jina.ai/v1/embeddings"
BATCH = 32


def embed_passages(texts: list[str]) -> list[list[float]]:
    headers = {
        "Authorization": f"Bearer {IngestConfig.JINA_API_KEY}",
        "Content-Type": "application/json",
    }
    out: list[list[float]] = []
    for i in range(0, len(texts), BATCH):
        batch = texts[i : i + BATCH]
        resp = httpx.post(
            JINA_URL,
            headers=headers,
            json={
                "model": IngestConfig.JINA_MODEL,
                "task": "retrieval.passage",
                "dimensions": IngestConfig.EMBEDDING_DIM,
                "input": batch,
            },
            timeout=120,
        )
        resp.raise_for_status()
        data = sorted(resp.json()["data"], key=lambda d: d["index"])
        out.extend(item["embedding"] for item in data)
    return out
