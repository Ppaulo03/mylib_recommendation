import asyncio
import inspect
import statistics
import tracemalloc
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Any, Protocol

from loguru import logger
from pyinstrument import Profiler
from slugify import slugify
from sqlalchemy.ext.asyncio import AsyncSession

from infrastructure.cache import get_redis_adapter
from infrastructure.queue.config import QUEUE_TRANSLATE
from infrastructure.queue.factory import get_message_broker
from shared.database.connection import db_manager
from shared.models.media import MediaType
from shared.schemas.media import MediaCreate
from shared.schemas.translation import TranslationMessage

from ..config import IngestSettings
from ..errors import IngestBusinessError, IngestTechnicalError
from .base_client import IngestorAPIClient


class GenreRepositoryPort(Protocol):
    """Port contract required by ingestor for genre persistence operations."""

    async def ensure_genres_batch(self, names: list[str], media_type: str) -> dict[str, Any]:
        """Ensure genres exist and return a slug-to-id map."""
        ...


class MediaRepositoryPort(Protocol):
    """Port contract required by ingestor for media persistence operations."""

    async def upsert_medias_batch(self, medias: list[MediaCreate]) -> dict[str, Any]:
        """Upsert media records and return slug-to-id map."""
        ...

    async def link_media_genres_batch(self, links: list[dict[str, Any]]) -> None:
        """Create media-genre link rows in batch."""
        ...


def _default_genre_repository_factory(session: AsyncSession) -> GenreRepositoryPort:
    """Build default concrete genre repository adapter."""
    from ..repositories.genre_repo import GenreRepository

    return GenreRepository(session)


def _default_media_repository_factory(session: AsyncSession) -> MediaRepositoryPort:
    """Build default concrete media repository adapter."""
    from ..repositories.media_repo import IngestMediaRepository

    return IngestMediaRepository(session)


class Ingestor:
    """Generic ingest orchestrator for year/page-based external sources."""

    def __init__(
        self,
        config: IngestSettings,
        client: IngestorAPIClient,
        media_type: MediaType,
        genre_func: Callable[[dict[str, Any]], list[str]],
        relevance_func: Callable[[dict[str, Any]], float],
        mapper_func: Callable[[dict[str, Any]], Awaitable[MediaCreate | None] | MediaCreate | None],
        map_max_concurrency: int = 15,
        enable_profiling: bool = False,
        genre_repository_factory: (Callable[[AsyncSession], GenreRepositoryPort] | None) = None,
        media_repository_factory: (Callable[[AsyncSession], MediaRepositoryPort] | None) = None,
    ) -> None:
        """Initialize source client, mapping functions, and persistence adapters."""
        self.config = config
        self.client = client
        self.relevance_func = relevance_func
        self.genre_func = genre_func
        self.map_to_media = mapper_func
        self.media_type = media_type
        self._map_sem = asyncio.Semaphore(map_max_concurrency)
        self.enable_profiling = enable_profiling
        self.log = logger.bind(media=self.media_type.value.upper()[:3])
        self._current_year: int | None = None
        self._current_page: int | None = None
        self._active_checkpoint_key: str | None = None
        self._genre_repository_factory = (
            genre_repository_factory or _default_genre_repository_factory
        )
        self._media_repository_factory = (
            media_repository_factory or _default_media_repository_factory
        )

    @asynccontextmanager
    async def _profile_scope(self, label: str) -> AsyncIterator[None]:
        if not self.enable_profiling:
            yield
            return

        profiler = Profiler(async_mode="enabled")
        profiler.start()
        try:
            yield
        finally:
            profiler.stop()
            output = profiler.output_text(unicode=True, color=True)
            self.log.info(f"\n[PERF REPORT - {label}]\n{output}")

    def _checkpoint_key(self, force_active_only: bool) -> str:
        """Build a Redis key unique to this ingestor class and run mode."""
        scope = "active" if force_active_only else "full"
        return f"ingest:checkpoint:{self.__class__.__name__}:{scope}"

    async def post_map(self, batch_medias: list[MediaCreate]) -> None:
        """Execute hook after mapping and before DB upsert. Override to enrich batch_medias."""

    async def process_page(
        self,
        session: AsyncSession,
        year: int,
        page: int,
        relevance: float,
    ) -> tuple[int, float]:
        """Process a single results page and persist to the database."""
        genre_repo = self._genre_repository_factory(session)
        media_repo = self._media_repository_factory(session)

        with self.log.contextualize(
            task="API_FETCH",
            page=page,
            media=self.media_type.value.upper()[:3],
        ):
            all_details = await self.client.fetch(year, page, target_relevance=relevance)

        if not all_details:
            return 0, 0.0

        batch_medias: list[MediaCreate] = []
        unique_genre_names = set()
        media_genre_map = {}
        all_relevance_counts = []

        async def _inner_process(item_details: dict[str, Any]) -> None:
            async with self._map_sem:
                rel = self.relevance_func(item_details)
                all_relevance_counts.append(rel)

                if rel < self.config.MIN_RELEVANCE_FOR_PROCESSING:
                    return
                result = self.map_to_media(item_details)
                media_obj = await result if inspect.isawaitable(result) else result
                if not media_obj:
                    return
                batch_medias.append(media_obj)
                genres = self.genre_func(item_details)

                if genres:
                    unique_genre_names.update(genres)
                    media_genre_map[media_obj.slug] = [
                        f"{self.media_type.value.lower()}-{slugify(n)}" for n in genres
                    ]

        await asyncio.gather(*[_inner_process(item) for item in all_details])

        if not batch_medias:
            return 0, (statistics.median(all_relevance_counts) if all_relevance_counts else 0.0)

        await self.post_map(batch_medias)

        with self.log.contextualize(
            task="DB_UPSERT",
            page=page,
            media=self.media_type.value.upper()[:3],
        ):
            deduped_genres = list({slugify(n): n for n in unique_genre_names}.values())
            genre_id_map = await genre_repo.ensure_genres_batch(
                deduped_genres, self.media_type.value
            )
            media_id_map = await media_repo.upsert_medias_batch(batch_medias)
            links = [
                {"m_id": media_id_map[m_slug], "g_id": genre_id_map[g_slug]}
                for m_slug, g_slugs in media_genre_map.items()
                for g_slug in g_slugs
                if m_slug in media_id_map and g_slug in genre_id_map
            ]
            if links:
                await media_repo.link_media_genres_batch(links)

        # Gatilho de tradução assíncrona se houver mídias pendentes no lote
        if any(not m.is_translated for m in batch_medias):
            try:
                broker = get_message_broker()
                await broker.publish(
                    TranslationMessage(),
                    queue_name=QUEUE_TRANSLATE,
                )
            except Exception:
                self.log.exception("Falha ao disparar gatilho de tradução")

        median_rel = statistics.median(all_relevance_counts) if all_relevance_counts else 0.0
        return len(batch_medias), median_rel

    async def ingest(self, year: int, relevance: float, start_page: int = 0) -> None:
        """Gerencia o fluxo de páginas para um ano específico."""
        async with self._profile_scope(f"ANO_{year}"):
            start_time = datetime.now()
            total_medias = 0
            page = start_page
            strikes = 0

            self.log.info(
                f"START | Ano: {year}"
                + (f" | Retomando da página {start_page}" if start_page else "")
            )
            self._current_year = year
            while page < 500 and strikes < self.config.MAX_NOT_RELEVANT_PAGES:
                self._current_page = page
                try:
                    async with db_manager.get_session() as session:
                        count, median_rel = await self.process_page(
                            session, year, page, relevance=relevance
                        )

                    total_medias += count
                    if self._active_checkpoint_key:
                        await get_redis_adapter().set(
                            self._active_checkpoint_key, {"year": year, "page": page + 1}
                        )
                    is_relevant = median_rel >= relevance and count > 0
                    log_msg = f"Ano {year} | Pág {page} | Mediana: {median_rel:6.1f}"

                    if not is_relevant:
                        strikes += 1
                        self.log.warning(
                            f"{log_msg} | Strike {strikes}/{self.config.MAX_NOT_RELEVANT_PAGES}"
                        )
                    else:
                        strikes = 0

                    self.log.info(f"{log_msg} | Processados: {count:2}")
                    page += 1

                except IngestBusinessError as e:
                    strikes += 1
                    self.log.warning(
                        f"Erro de negócio na página {page} do ano {year}: {e} "
                        f"| Strike {strikes}/{self.config.MAX_NOT_RELEVANT_PAGES}"
                    )
                    page += 1
                except IngestTechnicalError:
                    strikes += 1
                    self.log.exception(
                        f"Erro técnico na página {page} do ano {year} "
                        f"| Strike {strikes}/{self.config.MAX_NOT_RELEVANT_PAGES}"
                    )
                    page += 1
                    await asyncio.sleep(2)
                except (ConnectionRefusedError, OSError) as e:
                    self.log.critical(
                        f"Banco inacessível na página {page} do ano {year}: {e!r} — abortando ingestão."
                    )
                    raise
                except Exception:
                    strikes += 1
                    self.log.exception(
                        f"Erro técnico inesperado na página {page} do ano {year} "
                        f"| Strike {strikes}/{self.config.MAX_NOT_RELEVANT_PAGES}"
                    )
                    page += 1
                    await asyncio.sleep(2)

            duration = (datetime.now() - start_time).total_seconds()
            self.log.success(
                f"FINALIZADO ANO {year}: {total_medias} mídias em {duration:.1f}s"
                f" ({total_medias / max(duration, 1):.2f} m/s)"
            )

    async def _heartbeat(self, start_time: datetime, interval: int = 120) -> None:
        """Log progress and memory usage periodically while ingest is running."""
        tracemalloc.start()
        while True:
            await asyncio.sleep(interval)
            elapsed = (datetime.now() - start_time).total_seconds()
            minutes, seconds = divmod(int(elapsed), 60)
            current, peak = tracemalloc.get_traced_memory()
            self.log.info(
                "Ingest em andamento... ({:02d}m {:02d}s | ano: {} | pág: {} | RAM atual: {:.1f}MB | pico: {:.1f}MB)",
                minutes,
                seconds,
                self._current_year,
                self._current_page,
                current / 1024 / 1024,
                peak / 1024 / 1024,
            )

    async def run(self, force_active_only: bool = False) -> None:
        """Run ingest for active years and optional historical backfill."""
        active_years = [
            self.config.current_year - i for i in range(self.config.ACTIVE_WINDOW_YEARS)
        ]

        queue = active_years
        if self.config.BACKFILL_ENABLED and not force_active_only:
            historical = range(active_years[-1] - 1, self.config.START_YEAR_HISTORICAL - 1, -1)
            queue += list(historical)

        redis = get_redis_adapter()
        ck_key = self._checkpoint_key(force_active_only)
        self._active_checkpoint_key = ck_key

        checkpoint = await redis.get(ck_key)
        resume_year: int | None = checkpoint["year"] if checkpoint else None
        resume_page: int | None = checkpoint["page"] if checkpoint else None

        if resume_year is not None and resume_year in queue:
            queue_to_process = queue[queue.index(resume_year) :]
            self.log.info(
                f"Checkpoint encontrado: retomando do ano {resume_year}, página {resume_page}"
            )
        else:
            queue_to_process = queue
            resume_year = None
            resume_page = None

        self.log.info(
            f"Iniciando Ingestão. Fila: {len(queue_to_process)} anos. Profiling: {self.enable_profiling}"
        )

        start_time = datetime.now()
        heartbeat_task = asyncio.create_task(self._heartbeat(start_time))
        try:
            for year in queue_to_process:
                target_relevance = (
                    self.config.RELEVANCE_ACTIVE_YEAR
                    if year in active_years
                    else self.config.RELEVANCE_HISTORICAL_YEAR
                )
                start_page = (resume_page or 0) if year == resume_year else 0
                resume_year = None
                resume_page = None
                await self.ingest(year, target_relevance, start_page=start_page)
            await redis.delete(ck_key)
            self.log.info("Ingestão concluída — checkpoint removido.")
        finally:
            heartbeat_task.cancel()
