"""Qdrant adapter for write-side (indexing) vector operations."""

import asyncio
from typing import Protocol, TypeVar

from loguru import logger
from qdrant_client import models
from qdrant_client.http.exceptions import ResponseHandlingException, UnexpectedResponse

from infrastructure.vector._client_builder import build_async_qdrant_client

QDRANT_UNAVAILABLE_ERROR = "Qdrant unavailable during vector ingestion startup"
QDRANT_UPSERT_RETRY_ERROR = "Qdrant upsert failed after retries"
QDRANT_COLLECTION_CHECK_ERROR = "Failed to verify Qdrant collection"

ErrorType = TypeVar("ErrorType", bound=Exception)


class QdrantIndexSettings(Protocol):
    """Settings required to initialize Qdrant index adapter."""

    VECTOR_COLLECTION_NAME: str
    VECTOR_UPSERT_BATCH_SIZE: int
    QDRANT_URL: str
    QDRANT_API_KEY: str | None
    QDRANT_PREFER_GRPC: bool
    QDRANT_TIMEOUT_SECONDS: int
    QDRANT_HOST: str | None
    QDRANT_PORT: int | None
    QDRANT_HTTPS: bool | None


def _is_collection_missing_error(exc: Exception) -> bool:
    if isinstance(exc, UnexpectedResponse):
        return getattr(exc, "status_code", None) == 404
    if isinstance(exc, ResponseHandlingException):
        source = getattr(exc, "source", None)
        if isinstance(source, UnexpectedResponse):
            return getattr(source, "status_code", None) == 404
    return False


class QdrantIndexAdapter:
    """Manages Qdrant collection lifecycle and upsert operations for ingestion."""

    def __init__(
        self,
        settings: QdrantIndexSettings,
        error_cls: type[ErrorType] = RuntimeError,
    ) -> None:
        self.settings = settings
        self._error_cls = error_cls
        self.log = logger.bind(media="VEC")
        s = settings
        self.client = build_async_qdrant_client(
            url=s.QDRANT_URL,
            api_key=s.QDRANT_API_KEY,
            prefer_grpc=s.QDRANT_PREFER_GRPC,
            timeout=s.QDRANT_TIMEOUT_SECONDS,
            host=s.QDRANT_HOST,
            port=s.QDRANT_PORT,
            https=s.QDRANT_HTTPS,
        )

    async def ensure_collection(self, vector_size: int) -> None:
        """Ensure collection exists, creating it with indexes if needed."""
        collection_name = self.settings.VECTOR_COLLECTION_NAME
        await self._wait_until_ready()

        try:
            collection_exists = await self.client.collection_exists(collection_name)
        except (ResponseHandlingException, UnexpectedResponse) as exc:
            if _is_collection_missing_error(exc):
                collection_exists = False
                self.log.info(f"Colecao '{collection_name}' nao encontrada no Qdrant, criando...")
            else:
                self.log.exception(f"Falha ao verificar colecao '{collection_name}' no Qdrant")
                raise self._error_cls(QDRANT_COLLECTION_CHECK_ERROR) from exc

        if collection_exists:
            self.log.info(f"Colecao '{collection_name}' ja existe no Qdrant.")
            return

        vectors_config = {
            name: models.VectorParams(size=vector_size, distance=models.Distance.COSINE)
            for name in ("text", "image", "multimodal")
        }
        await self.client.create_collection(
            collection_name=collection_name,
            vectors_config=vectors_config,
        )
        self.log.success(f"Colecao '{collection_name}' criada com vetores de {vector_size} dims.")
        await self._create_field_indexes(collection_name)

    async def _wait_until_ready(self, max_retries: int = 10) -> None:
        """Wait for Qdrant with exponential backoff."""
        wait_time = 2.0
        for attempt in range(max_retries):
            try:
                await self.client.get_collections()
                self.log.success("Qdrant esta pronto!")
            except Exception as e:
                if attempt == max_retries - 1:
                    self.log.critical(
                        f"Qdrant nao disponivel em {self.settings.QDRANT_URL} "
                        f"apos {max_retries} tentativas. Erro: {e}"
                    )
                    raise self._error_cls(QDRANT_UNAVAILABLE_ERROR) from e
                self.log.warning(
                    f"Tentativa {attempt + 1}/{max_retries}: aguardando Qdrant, "
                    f"tentando em {wait_time:.0f}s... {e}"
                )
                await asyncio.sleep(wait_time)
                wait_time *= 1.5

    async def _create_field_indexes(self, collection_name: str) -> None:
        try:
            await self.client.create_payload_index(
                collection_name=collection_name,
                field_name="category",
                field_schema=models.PayloadSchemaType.KEYWORD,
            )
            self.log.info("Indice criado para campo 'category'")
        except Exception as exc:  # noqa: BLE001
            if "already exists" in str(exc):
                self.log.info("Indice ja existe para campo 'category'")
            else:
                self.log.warning(f"Erro ao criar indice 'category': {exc}")

    async def upsert_in_chunks(self, points: list[models.PointStruct]) -> None:
        """Upsert points in configured chunk sizes with per-chunk retry."""
        chunk_size = self.settings.VECTOR_UPSERT_BATCH_SIZE
        collection_name = self.settings.VECTOR_COLLECTION_NAME
        for i in range(0, len(points), chunk_size):
            await self._upsert_with_retry(collection_name, points[i : i + chunk_size])

    async def _upsert_with_retry(
        self,
        collection_name: str,
        points: list[models.PointStruct],
        max_retries: int = 3,
    ) -> None:
        wait_time = 1.0
        for attempt in range(max_retries):
            try:
                await self.client.upsert(
                    collection_name=collection_name,
                    points=points,
                    wait=True,
                )
            except Exception as e:
                if attempt == max_retries - 1:
                    raise self._error_cls(QDRANT_UPSERT_RETRY_ERROR) from e
                self.log.warning(
                    f"Tentativa {attempt + 1} de upsert falhou, aguardando {wait_time:.1f}s: {e}"
                )
                await asyncio.sleep(wait_time)
                wait_time *= 2
            else:
                return

    async def close(self) -> None:
        """Close the Qdrant async client."""
        close_result = self.client.close()
        if asyncio.iscoroutine(close_result):
            await close_result
