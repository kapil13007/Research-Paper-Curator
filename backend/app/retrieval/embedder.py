"""Jina Embeddings client. Uses task-specific modes:
- retrieval.passage  -> for indexing document chunks (ingestion side)
- retrieval.query    -> for embedding user questions (query side)
"""
import httpx

from app.config import get_settings
from app.db.redis_cache import cache_get, cache_set

settings = get_settings()

JINA_URL = "https://api.jina.ai/v1/embeddings"


async def embed(texts: list[str], task: str) -> list[list[float]]:
    """Embed a batch of texts with the given Jina task mode."""
    headers = {
        "Authorization": f"Bearer {settings.jina_api_key}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": settings.jina_model,
        "task": task,
        "dimensions": settings.embedding_dim,
        "input": texts,
    }
    async with httpx.AsyncClient(timeout=60) as client:
        resp = await client.post(JINA_URL, headers=headers, json=payload)
        resp.raise_for_status()
        data = resp.json()["data"]
    # API returns items with an index — sort to preserve input order
    return [item["embedding"] for item in sorted(data, key=lambda d: d["index"])]


async def embed_query(question: str) -> list[float]:
    """Embed a single user query (cached in Redis)."""
    cached = await cache_get("qemb", question)
    if cached:
        return cached
    vec = (await embed([question], task="retrieval.query"))[0]
    await cache_set("qemb", question, vec)
    return vec
