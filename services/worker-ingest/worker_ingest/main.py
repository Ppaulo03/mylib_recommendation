"""Orchestrator entrypoint for ingest worker flows."""

import asyncio

from loguru import logger

from infrastructure.api_clients import (
    IGDBClient,
    MALClient,
    TMDBClient,
    TranslateClient,
)
from infrastructure.observability.logger import setup_global_logger
from shared.database.connection import db_manager

from .sources.igdb import IGDBIngestor
from .sources.mal import MALIngestorAnime, MALIngestorManga
from .sources.tmdb import TMDBMovieIngestor, TMDBSeriesIngestor

# ---------------------------------------------------------------------------
# Atomic job functions — each can be called independently
# ---------------------------------------------------------------------------


async def run_source_tmdb_movie(force_active_only: bool = False) -> None:
    """Run TMDB movie ingestion only."""
    await TMDBMovieIngestor().run(force_active_only=force_active_only)


async def run_source_tmdb_series(force_active_only: bool = False) -> None:
    """Run TMDB series ingestion only."""
    await TMDBSeriesIngestor().run(force_active_only=force_active_only)


async def run_source_igdb(force_active_only: bool = False) -> None:
    """Run IGDB game ingestion only."""
    enable_prof = False
    await IGDBIngestor(enable_profiling=enable_prof).run(force_active_only=force_active_only)


async def run_source_mal_anime(force_active_only: bool = False) -> None:
    """Run MAL anime ingestion only."""
    enable_prof = False
    await MALIngestorAnime(enable_profiling=enable_prof).run(force_active_only=force_active_only)


async def run_source_mal_manga(force_active_only: bool = False) -> None:
    """Run MAL manga ingestion only."""
    enable_prof = False
    await MALIngestorManga(enable_profiling=enable_prof).run(force_active_only=force_active_only)


async def run_recalculate_popularity() -> None:
    """Recalculate popularity scores and sync to Qdrant."""
    from .jobs.recalculate_popularity import (
        recalculate_popularity_by_category,
        sync_qdrant_payloads,
    )

    logger.info("Recalculando scores de popularidade no banco de dados...")
    await recalculate_popularity_by_category(skip_sync=False)
    logger.info("Sincronizando payloads finais com Qdrant...")
    await sync_qdrant_payloads()


async def run_purge_popularity(threshold: int = 21) -> None:
    """Purge low-popularity items from the database."""
    from .jobs.purge_low_popularity import purge_low_popularity_items

    logger.info("Iniciando purga de itens com baixa popularidade (Threshold: {})...", threshold)
    await purge_low_popularity_items(threshold=threshold)


async def run_translate() -> None:
    """Translate all pending media synopses directly (no RabbitMQ required)."""
    from worker_translate.jobs.translate import run_translation_job

    await run_translation_job()


async def run_vector_ingest() -> None:
    """Run vector indexing and sync Qdrant payloads."""
    from .jobs.recalculate_popularity import sync_qdrant_payloads
    from .vector.ingestor import VectorIngestor

    logger.info("Iniciando indexação vetorial no Qdrant...")
    await VectorIngestor().run()
    logger.info("Sincronizando payloads finais com Qdrant...")
    await sync_qdrant_payloads()


# ---------------------------------------------------------------------------
# Full orchestration — composes all atomic jobs
# ---------------------------------------------------------------------------


async def run_ingestors(force_active_only: bool = False) -> None:
    """Run all ingest sources in parallel, then popularity jobs and optional vector ingest."""
    enable_prof = False
    setup_global_logger(service_name="ingest_orchestrator")

    async def run_mal_sequential() -> None:
        logger.info("Iniciando fluxo MAL: Anime -> Manga")
        await MALIngestorAnime(enable_profiling=enable_prof).run(
            force_active_only=force_active_only
        )
        await MALIngestorManga(enable_profiling=enable_prof).run(
            force_active_only=force_active_only
        )

    tasks_to_run = [
        TMDBMovieIngestor(enable_profiling=enable_prof).run(force_active_only=force_active_only),
        TMDBSeriesIngestor(enable_profiling=enable_prof).run(force_active_only=force_active_only),
        IGDBIngestor(enable_profiling=enable_prof).run(force_active_only=force_active_only),
        run_mal_sequential(),
    ]

    logger.info(
        "Iniciando Orquestrador Master (Active Only: {}): {} tarefas em paralelo.",
        force_active_only,
        len(tasks_to_run),
    )

    await asyncio.gather(*tasks_to_run)

    from .jobs.recalculate_popularity import recalculate_popularity_by_category

    logger.info("Recalculando scores de popularidade no banco de dados...")
    await recalculate_popularity_by_category(skip_sync=True)

    await run_purge_popularity()

    logger.info("Traduzindo sinopses pendentes...")
    await run_translate()


# ---------------------------------------------------------------------------
# Cleanup
# ---------------------------------------------------------------------------


async def cleanup() -> None:
    """Close API clients and DB resources used by ingest workers."""
    logger.info("Closing all API and Database resources...")

    clients_to_close = [
        TMDBClient(),
        MALClient(),
        IGDBClient(),
        TranslateClient(),
    ]

    await asyncio.gather(*[client.close() for client in clients_to_close], return_exceptions=True)

    await db_manager.close()
    logger.success("Orquestrador finalizado com sucesso.")


if __name__ == "__main__":
    try:
        asyncio.run(run_ingestors())
    except KeyboardInterrupt:
        logger.warning("Interrompido manualmente pelo usuário.")
