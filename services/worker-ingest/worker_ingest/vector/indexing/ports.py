"""Write-side port for vector index operations used by the indexing pipeline."""

from typing import Protocol

from qdrant_client import models


class VectorIndexPort(Protocol):
    """Port for vector collection management and upsert operations."""

    async def ensure_collection(self, vector_size: int) -> None:
        """Ensure the vector collection exists, creating it if needed."""
        ...

    async def upsert_in_chunks(self, points: list[models.PointStruct]) -> None:
        """Upsert a list of points in configured chunk sizes."""
        ...

    async def close(self) -> None:
        """Release underlying connection resources."""
        ...
