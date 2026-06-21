"""Configuration objects for ingest and vector indexing workers."""

from datetime import datetime
from zoneinfo import ZoneInfo

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class IngestSettings(BaseSettings):
    """Base settings shared across all ingest source pipelines."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    ACTIVE_WINDOW_YEARS: int = 2
    START_YEAR_HISTORICAL: int = 1950

    # --- LIMITES DE PÁGINAS ---
    RELEVANCE_ACTIVE_YEAR: int = 5
    RELEVANCE_HISTORICAL_YEAR: int = 10
    MAX_NOT_RELEVANT_PAGES: int = 5

    MIN_RELEVANCE_FOR_PROCESSING: int = 5
    MAX_CONCURRENT_REQUESTS: int = 10
    BACKFILL_ENABLED: bool = True

    @property
    def current_year(self) -> int:
        """Return the current UTC year used as ingest reference."""
        return datetime.now().year


class MovieIngestSettings(IngestSettings):
    """Settings for movie ingest source."""

    START_YEAR_HISTORICAL: int = 1900


class SeriesIngestSettings(IngestSettings):
    """Settings for series ingest source."""

    pass


class AnimeIngestSettings(IngestSettings):
    """Settings for anime ingest source."""

    MAX_CONCURRENT_REQUESTS: int = 1


class MangaIngestSettings(IngestSettings):
    """Settings for manga ingest source."""

    MAX_CONCURRENT_REQUESTS: int = 1


class GameIngestSettings(IngestSettings):
    """Settings for game ingest source."""

    START_YEAR_HISTORICAL: int = 1971
    PAGE_LIMIT: int = 50


class VectorIngestSettings(BaseSettings):
    """Settings for multimodal vector indexing and Qdrant sync."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    VECTOR_INGEST_ENABLED: bool = False
    VECTOR_INCREMENTAL_ENABLED: bool = True
    VECTOR_COLLECTION_NAME: str = Field(
        default="medias_multimodal",
        validation_alias=AliasChoices("QDRANT_COLLECTION_NAME", "VECTOR_COLLECTION_NAME"),
    )
    VECTOR_BATCH_SIZE: int = 64
    VECTOR_UPSERT_BATCH_SIZE: int = 64
    VECTOR_CHECKPOINT_FILE: str = "logs/vector_ingest_checkpoint.json"

    QDRANT_URL: str = "http://localhost:6333"
    QDRANT_API_KEY: str | None = None
    QDRANT_HOST: str | None = Field(default=None, alias="QDRANT_HOST")
    QDRANT_PORT: int | None = Field(default=None, alias="QDRANT_PORT")
    QDRANT_HTTPS: bool | None = Field(default=None, alias="QDRANT_HTTPS")
    QDRANT_PREFER_GRPC: bool = False
    QDRANT_TIMEOUT_SECONDS: int = 30

    EMBEDDING_BACKEND: str = "sentence_transformers"
    EMBEDDING_MODEL_NAME: str | None = None
    EMBEDDING_REINDEX_SINCE_DATE: datetime | None = datetime(
        2026, 5, 31, 12, 0, 0, tzinfo=ZoneInfo("America/Sao_Paulo")
    )
    CLIP_MODEL_NAME: str = "sentence-transformers/clip-ViT-B-32"
    IMAGE_DOWNLOAD_TIMEOUT_SECONDS: int = 15
    IMAGE_DOWNLOAD_MAX_CONCURRENCY: int = 8

    @property
    def effective_embedding_model_name(self) -> str:
        """Prefer generic embedding model name, fallback to legacy CLIP setting."""
        return self.EMBEDDING_MODEL_NAME or self.CLIP_MODEL_NAME


movie_ingest_settings = MovieIngestSettings()
series_ingest_settings = SeriesIngestSettings()
anime_ingest_settings = AnimeIngestSettings()
manga_ingest_settings = MangaIngestSettings()
game_ingest_settings = GameIngestSettings()
vector_ingest_settings = VectorIngestSettings()
