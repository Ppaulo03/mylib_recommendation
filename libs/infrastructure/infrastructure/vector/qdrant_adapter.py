from typing import Any

from qdrant_client import models
from qdrant_client.http.exceptions import ResponseHandlingException, UnexpectedResponse

from api.core.exceptions import RecommendationProviderError
from infrastructure.vector._client_builder import build_async_qdrant_client


class QdrantAdapter:
    """Adapter for Qdrant vector database operations."""

    def __init__(
        self,
        qdrant_url: str,
        qdrant_api_key: str | None,
        collection_name: str,
        vector_name: str,
        prefer_grpc: bool = False,
        timeout: int = 30,
        qdrant_host: str | None = None,
        qdrant_port: int | None = None,
        qdrant_https: bool | None = None,
    ) -> None:
        """Initialize the Qdrant client."""
        self.collection_name = collection_name
        self.vector_name = vector_name
        self.client = build_async_qdrant_client(
            url=qdrant_url,
            api_key=qdrant_api_key,
            prefer_grpc=prefer_grpc,
            timeout=timeout,
            host=qdrant_host,
            port=qdrant_port,
            https=qdrant_https,
        )

    def _format_qdrant_exception(self, exc: Exception) -> str:
        exc_type = exc.__class__.__name__
        if isinstance(exc, UnexpectedResponse):
            try:
                structured = exc.structured()
            except (AttributeError, TypeError, ValueError):
                status = getattr(exc, "status_code", "Unknown")
                reason = getattr(exc, "reason_phrase", "Error")
                content = getattr(exc, "content", "")
                if not content:
                    content = str(exc)
                return f"[{exc_type}] {status} {reason}: {content}"
            else:
                status = getattr(exc, "status_code", "Unknown")
                reason = getattr(exc, "reason_phrase", "Error")
                return f"[{exc_type}] {status} {reason}: {structured}"

        if isinstance(exc, ResponseHandlingException):
            source = getattr(exc, "source", None)
            if source is not None:
                if isinstance(source, UnexpectedResponse):
                    return self._format_qdrant_exception(source)
                return f"[{exc_type}] Source: {source.__class__.__name__} - {source}"

        return f"[{exc_type}] {exc!s}"

    async def retrieve_vectors(self, ids: list[str]) -> list[dict[str, Any]]:
        """Retrieve vectors and payloads for given IDs."""
        try:
            records = await self.client.retrieve(
                collection_name=self.collection_name,
                ids=ids,
                with_payload=True,
                with_vectors=True,
            )
            return [
                {
                    "id": str(r.id),
                    "payload": r.payload,
                    "vector": self._extract_vector_value(r),
                }
                for r in records
            ]
        except (ResponseHandlingException, UnexpectedResponse) as exc:
            msg = f"Qdrant retrieve failed: {self._format_qdrant_exception(exc)}"
            raise RecommendationProviderError(msg) from exc

    def _extract_vector_value(self, record: models.Record) -> list[float] | None:
        vector = record.vector
        if vector is None:
            return None
        if isinstance(vector, dict):
            selected = vector.get(self.vector_name)
            if isinstance(selected, list):
                return [float(v) for v in selected if isinstance(v, int | float)]
            return None
        if isinstance(vector, list):
            return [float(v) for v in vector if isinstance(v, int | float)]
        return None

    async def query_by_vector(
        self,
        vector: list[float],
        category: str,
        limit: int,
        with_payload: bool = True,
    ) -> list[dict[str, Any]]:
        """Search for similar items using a vector query."""
        q_filter = models.Filter(
            must=[
                models.FieldCondition(
                    key="category",
                    match=models.MatchValue(value=category),
                )
            ]
        )
        try:
            result = await self.client.query_points(
                collection_name=self.collection_name,
                query=vector,
                using=self.vector_name,
                limit=limit,
                with_payload=with_payload,
                with_vectors=False,
                query_filter=q_filter,
            )
            return [
                {
                    "id": str(p.id),
                    "score": float(p.score or 0.0),
                    "payload": p.payload,
                }
                for p in result.points
            ]
        except (ResponseHandlingException, UnexpectedResponse) as exc:
            msg = f"Qdrant search failed: {self._format_qdrant_exception(exc)}"
            raise RecommendationProviderError(msg) from exc

    async def close(self) -> None:
        """Close the Qdrant client."""
        await self.client.close()
