"""Main vector indexing pipeline: batch fetching, vectorization, and upsert loop."""

import asyncio
from collections.abc import Callable
from datetime import datetime
from decimal import Decimal
from typing import Any, Protocol
from uuid import UUID

import httpx
import numpy as np
from loguru import logger
from qdrant_client import models
from sqlalchemy.ext.asyncio import AsyncSession

from shared.database.connection import db_manager

from ...config import vector_ingest_settings
from ...errors import IngestTechnicalError
from ..embedders import MultimodalEmbedder
from .ports import VectorIndexPort

TOO_MANY_FAILED_BATCHES_ERROR = "Too many failed batches during vector ingestion"


class VectorMediaRepositoryPort(Protocol):
    """Port contract required by vector ingestor for media indexing persistence."""

    async def list_medias_for_vector_indexing_unindexed(
        self,
        limit: int,
        since_date: datetime | None = None,
    ) -> list[dict[str, Any]]:
        """List medias pending vector indexing."""
        ...

    async def mark_medias_as_vector_indexed(self, media_ids: list[str]) -> None:
        """Mark medias as indexed in vector store."""
        ...


def _default_media_repository_factory(
    session: AsyncSession,
) -> VectorMediaRepositoryPort:
    from ...repositories.media_repo import IngestMediaRepository

    return IngestMediaRepository(session)


class VectorIndexingPipeline:
    """Orchestrates the full media vectorization and Qdrant upsert loop."""

    def __init__(
        self,
        embedder: MultimodalEmbedder,
        index_client: VectorIndexPort,
        media_repository_factory: (
            Callable[[AsyncSession], VectorMediaRepositoryPort] | None
        ) = None,
    ) -> None:
        """Inject embedder, index client, and optional repository factory."""
        self.settings = vector_ingest_settings
        self.log = logger.bind(media="VEC")
        self.embedder = embedder
        self.index_client = index_client
        self._download_sem = asyncio.Semaphore(self.settings.IMAGE_DOWNLOAD_MAX_CONCURRENCY)
        self._media_repository_factory = (
            media_repository_factory or _default_media_repository_factory
        )

    async def run(self) -> None:
        """Run main ingest loop: ensure collection, then process batches until exhausted."""
        await self.index_client.ensure_collection(self.embedder.vector_size)

        batch_size = self.settings.VECTOR_BATCH_SIZE
        processed = 0
        started_at = datetime.now()
        failed_batches = 0

        self.log.info("Iniciando indexacao vetorial com rastreamento persistente na DB.")

        async with httpx.AsyncClient(
            timeout=self.settings.IMAGE_DOWNLOAD_TIMEOUT_SECONDS,
        ) as image_client:
            while True:
                async with db_manager.get_session() as session:
                    media_repo = self._media_repository_factory(session)
                    medias = await media_repo.list_medias_for_vector_indexing_unindexed(
                        limit=batch_size,
                        since_date=self.settings.EMBEDDING_REINDEX_SINCE_DATE,
                    )
                if not medias:
                    break

                try:
                    points = await self._vectorize_batch(medias, image_client)
                    await self.index_client.upsert_in_chunks(points)

                    async with db_manager.get_session() as session:
                        media_repo = self._media_repository_factory(session)
                        await media_repo.mark_medias_as_vector_indexed(
                            [str(m["id"]) for m in medias]
                        )

                    processed += len(medias)
                    elapsed = (datetime.now() - started_at).total_seconds()
                    rate = processed / elapsed if elapsed else 0.0
                    self.log.info(f"Lote: +{len(medias)} | total={processed} | taxa={rate:.2f}it/s")

                except Exception as e:
                    failed_batches += 1
                    self.log.error(
                        f"Erro ao processar lote (falhas={failed_batches}): {e}",
                        exc_info=True,
                    )
                    if failed_batches >= 5:
                        raise IngestTechnicalError(TOO_MANY_FAILED_BATCHES_ERROR) from e
                    wait_time = min(2**failed_batches, 60)
                    self.log.info(f"Aguardando {wait_time}s antes de tentar novamente...")
                    await asyncio.sleep(wait_time)

        elapsed = (datetime.now() - started_at).total_seconds()
        rate = processed / elapsed if elapsed else 0.0
        self.log.success(
            f"Indexacao finalizada. "
            f"Itens={processed} em {elapsed:.2f}s ({rate:.2f}it/s). "
            f"Falhas={failed_batches}"
        )
        await self.index_client.close()

    async def _vectorize_batch(
        self,
        medias: list[dict[str, Any]],
        image_client: httpx.AsyncClient,
    ) -> list[models.PointStruct]:
        texts = [self._build_text(media) for media in medias]
        text_matrix = await self.embedder.encode_texts(texts)

        image_blobs = await asyncio.gather(
            *[self._download_image(image_client, media.get("image_url")) for media in medias]
        )

        image_vectors: dict[int, list[float]] = {}
        available = [(idx, blob) for idx, blob in enumerate(image_blobs) if blob]
        if available:
            encoded = await self.embedder.encode_images([blob for _, blob in available])
            for (idx, _), img_vec in zip(available, encoded, strict=False):
                image_vectors[idx] = img_vec.tolist()

        zero_vector = [0.0] * self.embedder.vector_size
        points: list[models.PointStruct] = []

        for idx, media in enumerate(medias):
            text_vector = text_matrix[idx].tolist()
            image_vector = image_vectors.get(idx, zero_vector)
            has_image = idx in image_vectors

            points.append(
                models.PointStruct(
                    id=str(media["id"]),
                    vector={
                        "text": text_vector,
                        "image": image_vector,
                        "multimodal": self._build_multimodal_vector(
                            text_vector, image_vector, has_image
                        ),
                    },
                    payload=self._build_payload(media),
                )
            )

        return points

    async def _download_image(
        self,
        client: httpx.AsyncClient,
        image_url: str | None,
    ) -> bytes | None:
        if not image_url:
            return None
        async with self._download_sem:
            try:
                response = await client.get(image_url, follow_redirects=True)
                response.raise_for_status()
            except (httpx.HTTPError, OSError):
                return None
            else:
                return response.content

    @staticmethod
    def _build_text(media: dict[str, Any]) -> str:
        description = media.get("description_text") or ""
        return description.strip() if description else "Sem descricao"

    @staticmethod
    def _build_payload(media: dict[str, Any]) -> dict[str, Any]:
        def _coerce(v: Any) -> Any:
            if isinstance(v, UUID):
                return str(v)
            if isinstance(v, Decimal):
                return float(v)
            return v

        return {
            "category": _coerce(media.get("category")),
            "title_primary": _coerce(media.get("title_primary")),
            "description_text": _coerce(media.get("description_text")),
            "image_url": _coerce(media.get("image_url")),
            "release_year": _coerce(media.get("release_year")),
            "rating_avg": _coerce(media.get("rating_avg")),
            "rating_adjusted": _coerce(media.get("rating_adjusted")),
            "num_ratings": _coerce(media.get("num_ratings", 0)),
            "popularity": _coerce(media.get("popularity", 0)),
            "content_rating": _coerce(media.get("content_rating")),
        }

    @staticmethod
    def _build_multimodal_vector(
        text_vector: list[float],
        image_vector: list[float],
        has_image: bool,
    ) -> list[float]:
        if not has_image:
            return text_vector
        merged = (
            np.array(text_vector, dtype=np.float32) + np.array(image_vector, dtype=np.float32)
        ) / 2
        norm = np.linalg.norm(merged)
        if norm > 0:
            merged = merged / norm
        return merged.tolist()
