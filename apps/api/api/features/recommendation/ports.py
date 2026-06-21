from typing import Any, Protocol


class VectorSearchPort(Protocol):
    """Protocol for vector database operations."""

    async def retrieve_vectors(self, ids: list[str]) -> list[dict[str, Any]]: ...

    async def query_by_vector(
        self,
        vector: list[float],
        category: str,
        limit: int,
        with_payload: bool = True,
    ) -> list[dict[str, Any]]: ...
