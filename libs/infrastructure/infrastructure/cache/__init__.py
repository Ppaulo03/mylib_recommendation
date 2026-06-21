"""Cache infrastructure: Redis adapter and factory."""

from .redis_adapter import RedisAdapter, get_redis_adapter

__all__ = ["RedisAdapter", "get_redis_adapter"]
