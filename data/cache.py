"""Redis cache for query results and hot rule data."""

from __future__ import annotations

import json
from typing import Any, Optional

import redis.asyncio as aioredis

from core.config import get_settings
from core.logger import get_logger

logger = get_logger(__name__)

_redis: Optional[aioredis.Redis] = None


async def get_redis() -> aioredis.Redis:
    global _redis
    if _redis is None:
        settings = get_settings()
        _redis = aioredis.from_url(settings.redis_url, decode_responses=True)
    return _redis


async def cache_get(key: str) -> Optional[Any]:
    try:
        r = await get_redis()
        val = await r.get(key)
        return json.loads(val) if val else None
    except Exception as e:
        logger.warning("Redis get failed: %s", e)
        return None


async def cache_set(key: str, value: Any, ttl: int = 3600) -> None:
    try:
        r = await get_redis()
        await r.setex(key, ttl, json.dumps(value, default=str))
    except Exception as e:
        logger.warning("Redis set failed: %s", e)


async def cache_delete_pattern(pattern: str) -> int:
    try:
        r = await get_redis()
        keys = []
        async for key in r.scan_iter(match=pattern):
            keys.append(key)
        if keys:
            return await r.delete(*keys)
    except Exception as e:
        logger.warning("Redis delete failed: %s", e)
    return 0


async def flush_query_cache() -> int:
    return await cache_delete_pattern("query:*")


async def check_redis_health() -> str:
    try:
        r = await get_redis()
        await r.ping()
        return "healthy"
    except Exception:
        return "unhealthy"
