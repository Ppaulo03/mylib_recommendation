"""Composition root for the vector ingestion module."""

from collections.abc import Callable

from sqlalchemy.ext.asyncio import AsyncSession

from infrastructure.vector.factory import get_vector_index_client
from worker_ingest.config import vector_ingest_settings
from worker_ingest.errors import IngestTechnicalError

from .embedders import build_embedder
from .indexing import VectorIndexingPipeline, VectorMediaRepositoryPort


class VectorIngestor:
    """Composes embedder + index adapter + pipeline for vector ingestion."""

    def __init__(
        self,
        media_repository_factory: (
            Callable[[AsyncSession], VectorMediaRepositoryPort] | None
        ) = None,
    ) -> None:
        """Build embedder, index adapter, and pipeline from current settings."""
        settings = vector_ingest_settings
        embedder = build_embedder(
            backend=settings.EMBEDDING_BACKEND,
            model_name=settings.effective_embedding_model_name,
        )
        self._pipeline = VectorIndexingPipeline(
            embedder=embedder,
            index_client=get_vector_index_client(
                settings=settings,
                error_cls=IngestTechnicalError,
            ),
            media_repository_factory=media_repository_factory,
        )

    async def run(self) -> None:
        """Run the full vectorization and upsert pipeline."""
        await self._pipeline.run()
