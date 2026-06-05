from __future__ import annotations

import json
from typing import Any, Optional

from app.core.config import settings

_redis_client = None
_redis_disabled = False


def build_context_cache_key(
    user_id: int,
    farm_id: Optional[int] = None,
    plot_id: Optional[int] = None,
    diagnosis_session_id: Optional[int] = None,
) -> str:
    return (
        "farm-context:"
        f"user:{user_id}:"
        f"farm:{farm_id if farm_id is not None else 'all'}:"
        f"plot:{plot_id if plot_id is not None else 'all'}:"
        f"diagnosis:{diagnosis_session_id if diagnosis_session_id is not None else 'all'}"
    )


async def _get_redis_client():
    global _redis_client, _redis_disabled

    if _redis_disabled or not settings.REDIS_URL:
        return None

    if _redis_client is not None:
        return _redis_client

    try:
        from redis.asyncio import Redis

        client = Redis.from_url(settings.REDIS_URL, decode_responses=True)
        await client.ping()
        _redis_client = client
        return _redis_client
    except Exception:
        _redis_disabled = True
        _redis_client = None
        return None


async def get_cached_json(key: str) -> Optional[Any]:
    client = await _get_redis_client()
    if client is None:
        return None

    try:
        cached = await client.get(key)
        if not cached:
            return None
        return json.loads(cached)
    except Exception:
        return None


async def set_cached_json(key: str, value: Any, ttl_seconds: int = 300) -> None:
    client = await _get_redis_client()
    if client is None:
        return

    try:
        await client.set(key, json.dumps(value), ex=ttl_seconds)
    except Exception:
        return


async def invalidate_farm_context_cache(
    user_id: Optional[int] = None,
    farm_id: Optional[int] = None,
    plot_id: Optional[int] = None,
) -> None:
    client = await _get_redis_client()
    if client is None:
        return

    pattern = (
        "farm-context:"
        f"user:{user_id if user_id is not None else '*'}:"
        f"farm:{farm_id if farm_id is not None else '*'}:"
        f"plot:{plot_id if plot_id is not None else '*'}:"
        "diagnosis:*"
    )

    try:
        keys = [key async for key in client.scan_iter(match=pattern)]
        if keys:
            await client.delete(*keys)
    except Exception:
        return
