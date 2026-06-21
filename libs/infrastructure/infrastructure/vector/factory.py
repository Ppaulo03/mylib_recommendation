"""Factory for the write-side vector index adapter."""

from infrastructure.vector.qdrant_index_adapter import (
    QdrantIndexAdapter,
    QdrantIndexSettings,
)


def get_vector_index_client(
    settings: QdrantIndexSettings,
    error_cls: type[Exception] = RuntimeError,
) -> QdrantIndexAdapter:
    """Return a configured vector index adapter for ingestion."""
    return QdrantIndexAdapter(settings=settings, error_cls=error_cls)
