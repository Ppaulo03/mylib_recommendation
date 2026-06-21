"""IGDB ingest flow orchestration."""

import asyncio

from loguru import logger

from shared.models.media import MediaType

from ...config import game_ingest_settings
from ...core.base_ingestor import Ingestor
from ...errors import IngestBusinessError, IngestTechnicalError
from .client import IGDBIngestorClient
from .mapper import map_igdb_to_media


class IGDBIngestor(Ingestor):
    """Ingestor specialization for IGDB game catalog."""

    def __init__(self, enable_profiling: bool = False) -> None:
        """Build IGDB ingestor with game-focused mapping and ranking."""
        client = IGDBIngestorClient()

        super().__init__(
            config=game_ingest_settings,
            client=client,
            media_type=MediaType.game,
            genre_func=lambda details: list(
                set(
                    [genre.get("name") for genre in details.get("genres", [])]
                    + [theme.get("name") for theme in details.get("themes", [])]
                )
            ),
            relevance_func=lambda details: details.get("total_rating_count", 0) or 0,
            mapper_func=map_igdb_to_media,
            map_max_concurrency=10,
            enable_profiling=enable_profiling,
        )


async def main() -> None:
    """Run IGDB ingest standalone entrypoint."""
    from infrastructure.observability.logger import setup_global_logger

    setup_global_logger(service_name="igdb_ingest")
    enable_prof = False
    ingestor = IGDBIngestor(enable_profiling=enable_prof)

    logger.info("Iniciando Ingestão IGDB (Games)...")

    try:
        await ingestor.run()
    except IngestBusinessError as e:
        logger.error("Falha de negócio na ingestão IGDB: {}", e)
    except IngestTechnicalError as e:
        logger.critical("Falha técnica na ingestão IGDB: {}", e)
    except asyncio.CancelledError:
        raise
    except Exception:  # noqa: BLE001
        logger.exception("Falha técnica inesperada no Ingestor IGDB")
    finally:
        from infrastructure.api_clients import IGDBClient, TranslateClient

        await IGDBClient().close()
        await TranslateClient().close()
        logger.success("Sessões IGDB e Tradutor finalizadas.")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.warning("Interrompido pelo usuário.")
