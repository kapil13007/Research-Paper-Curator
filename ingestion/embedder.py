"""Sync Jina embedding client for ingestion (passage mode), batched with retry."""
import time

import httpx

from ingestion.config import IngestConfig

JINA_URL = "https://api.jina.ai/v1/embeddings"
BATCH = 8   # smaller batch to avoid rate limits
MAX_RETRIES = 5


def embed_passages(texts: list[str]) -> list[list[float]]:
    headers = {
        "Authorization": f"Bearer {IngestConfig.JINA_API_KEY}",
        "Content-Type": "application/json",
    }
    out: list[list[float]] = []
    for i in range(0, len(texts), BATCH):
        batch = texts[i : i + BATCH]
        for attempt in range(MAX_RETRIES):
            try:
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
                if resp.status_code == 429:
                    wait = 2 ** attempt * 5  # exponential backoff: 5, 10, 20, 40, 80s
                    print(f"[embedder] Rate limited, waiting {wait}s before retry...")
                    time.sleep(wait)
                    continue
                resp.raise_for_status()
                data = sorted(resp.json()["data"], key=lambda d: d["index"])
                out.extend(item["embedding"] for item in data)
                # Small delay between batches to stay under rate limit
                time.sleep(1)
                break
            except httpx.HTTPStatusError as e:
                if attempt == MAX_RETRIES - 1:
                    raise
                time.sleep(2 ** attempt * 5)
    return out