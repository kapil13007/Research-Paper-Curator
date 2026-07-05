"""Thin async Redis cache used on the query path (answers + query embeddings)."""
import hashlib
import json
from typing import Any, Optional

import redis.asyncio as redis

from app.config import get_settings

settings = get_settings()

_pool: redis.Redis | None = None


def get_redis() -> redis.Redis:
    global _pool
    if _pool is None:
        _pool = redis.Redis(
            host=settings.redis_host, port=settings.redis_port, decode_responses=True
        )
    return _pool


def _key(namespace: str, raw: str) -> str:
    return f"{namespace}:{hashlib.sha256(raw.encode()).hexdigest()}"


async def cache_get(namespace: str, raw_key: str) -> Optional[Any]:
    try:
        val = await get_redis().get(_key(namespace, raw_key))
        return json.loads(val) if val else None
    except Exception:
        return None  # cache must never break the request path


async def cache_set(namespace: str, raw_key: str, value: Any, ttl: int | None = None) -> None:
    try:
        await get_redis().set(
            _key(namespace, raw_key),
            json.dumps(value),
            ex=ttl or settings.redis_ttl_seconds,
        )
    except Exception:
        pass
