"""Redis client adapter for lightweight key-value operations."""

import contextlib
import json
from functools import lru_cache
from typing import Any

from loguru import logger

_CHECKPOINT_TTL = 259_200  # 3 days in seconds


class RedisAdapter:
    """Async Redis adapter with graceful fallback when Redis is unavailable."""

    def __init__(self, url: str) -> None:
        """Initialize the Redis adapter with connection URL and bound logger."""
        self._url = url
        self._client: Any | None = None
        self.log = logger.bind(request_id="REDIS")

    async def _get_client(self) -> Any | None:
        """Lazily build the Redis client; return None if unavailable."""
        if self._client is not None:
            return self._client
        try:
            import redis.asyncio as aioredis

            client = aioredis.from_url(self._url, decode_responses=True)
            await client.ping()  # type: ignore[misc]
            self._client = client
            self.log.debug("Redis conectado: {}", self._url)
        except Exception as e:  # noqa: BLE001
            self.log.warning("Redis indisponível — checkpoints desativados. Erro: {}", repr(e))
            self._client = None
        return self._client

    async def get(self, key: str) -> dict[str, Any] | None:
        """Return JSON-decoded value for key, or None on any failure."""
        client = await self._get_client()
        if client is None:
            return None
        try:
            raw = await client.get(key)
            return json.loads(raw) if raw is not None else None
        except Exception:  # noqa: BLE001
            self.log.warning("Redis GET falhou para '{}', ignorando.", key)
            return None

    async def set(self, key: str, value: dict[str, Any], ttl: int = _CHECKPOINT_TTL) -> None:
        """Persist value as JSON under key with TTL in seconds. No-op on failure."""
        client = await self._get_client()
        if client is None:
            return
        try:
            await client.set(key, json.dumps(value), ex=ttl)
        except Exception:  # noqa: BLE001
            self.log.warning("Redis SET falhou para '{}', ignorando.", key)

    async def delete(self, key: str) -> None:
        """Remove key from Redis. No-op on failure."""
        client = await self._get_client()
        if client is None:
            return
        try:
            await client.delete(key)
        except Exception:  # noqa: BLE001
            self.log.warning("Redis DELETE falhou para '{}', ignorando.", key)

    async def close(self) -> None:
        """Close the underlying connection pool if open."""
        if self._client is not None:
            with contextlib.suppress(Exception):
                await self._client.aclose()
            self._client = None


@lru_cache(maxsize=1)
def get_redis_adapter() -> RedisAdapter:
    """Return the singleton RedisAdapter configured from environment settings."""
    from infrastructure.settings import get_infrastructure_settings

    settings = get_infrastructure_settings()
    return RedisAdapter(url=settings.cache.REDIS_URL)
