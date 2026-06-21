"""Shared factory for building an AsyncQdrantClient from connection parameters."""

from qdrant_client import AsyncQdrantClient


def build_async_qdrant_client(
    url: str,
    api_key: str | None,
    prefer_grpc: bool = False,
    timeout: int = 30,
    host: str | None = None,
    port: int | None = None,
    https: bool | None = None,
) -> AsyncQdrantClient:
    """Build an AsyncQdrantClient from explicit host params or a URL."""
    if host:
        resolved_https = https if https is not None else False
        resolved_port = port or (443 if resolved_https else 6333)
        return AsyncQdrantClient(
            host=host,
            port=resolved_port,
            https=resolved_https,
            api_key=api_key,
            prefer_grpc=prefer_grpc,
            timeout=timeout,
        )

    return AsyncQdrantClient(
        url=url,
        api_key=api_key,
        prefer_grpc=prefer_grpc,
        timeout=timeout,
    )
