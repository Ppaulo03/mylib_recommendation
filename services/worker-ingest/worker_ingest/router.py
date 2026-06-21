import asyncio
from collections.abc import Callable
from typing import Literal

from faststream.middlewares import AckPolicy
from faststream.rabbit import RabbitRouter
from loguru import logger
from pydantic import BaseModel

from infrastructure.queue.config import QUEUE_INGEST_FULL, QUEUE_TRANSLATE
from infrastructure.queue.factory import get_message_broker
from shared.database.connection import db_manager
from shared.schemas.translation import TranslationMessage

from .main import (
    run_ingestors,
    run_purge_popularity,
    run_recalculate_popularity,
    run_source_igdb,
    run_source_mal_anime,
    run_source_mal_manga,
    run_source_tmdb_movie,
    run_source_tmdb_series,
    run_vector_ingest,
)

router = RabbitRouter()

IngestAction = Literal[
    "full",
    "source_tmdb_movie",
    "source_tmdb_series",
    "source_igdb",
    "source_mal_anime",
    "source_mal_manga",
    "recalculate_popularity",
    "purge_popularity",
    "vector_ingest",
]


class IngestMessage(BaseModel):
    """Payload for ingest queue messages."""

    action: IngestAction = "full"
    only_active: bool = False
    threshold: int = 21


def _make_handler(msg: IngestMessage) -> Callable:
    match msg.action:
        case "source_tmdb_movie":
            return lambda: run_source_tmdb_movie(msg.only_active)
        case "source_tmdb_series":
            return lambda: run_source_tmdb_series(msg.only_active)
        case "source_igdb":
            return lambda: run_source_igdb(msg.only_active)
        case "source_mal_anime":
            return lambda: run_source_mal_anime(msg.only_active)
        case "source_mal_manga":
            return lambda: run_source_mal_manga(msg.only_active)
        case "recalculate_popularity":
            return run_recalculate_popularity
        case "purge_popularity":
            return lambda: run_purge_popularity(msg.threshold)
        case "vector_ingest":
            return run_vector_ingest
        case _:  # "full"
            return lambda: run_ingestors(msg.only_active)


@router.subscriber(QUEUE_INGEST_FULL, ack_policy=AckPolicy.ACK_FIRST)
async def handle_ingest(msg: IngestMessage) -> None:
    """Route ingest messages and handle the full pipeline synchronization."""
    logger.info(
        "Solicitação de ingestão recebida. (action={}, active_only={})",
        msg.action,
        msg.only_active,
    )

    try:
        # 1. Executa a tarefa principal (Ingestão bruta)
        handler = _make_handler(msg)
        await handler()

        # 2. Se for uma ingestão completa, coordena a orquestração de tradução e vetorização
        if msg.action == "full":
            logger.info(
                "Ingestão bruta finalizada. Iniciando coordenação de tradução e vetorização..."
            )

            broker = get_message_broker()

            async def trigger_translation() -> None:
                try:
                    await broker.publish(TranslationMessage(), queue_name=QUEUE_TRANSLATE)
                except Exception:  # noqa: BLE001
                    logger.exception("Falha ao disparar gatilho de tradução")

            # Gatilho inicial de tradução global
            await trigger_translation()

            # 3. Espera não bloqueante pelas traduções usando o repositório especializado
            from shared.repositories.translation import TranslateRepository

            logger.info("Aguardando conclusão de todas as traduções pendentes...")
            while True:
                async with db_manager.get_session() as session:
                    repo = TranslateRepository(session)
                    pending = await repo.get_pending_translations_count()

                if pending == 0:
                    logger.success("Traduções concluídas. Prosseguindo para vetorização.")
                    break

                logger.info(
                    f"Ainda restam {pending} mídias. Reforçando gatilho e aguardando 30s..."
                )
                await trigger_translation()
                await asyncio.sleep(30)

            # 4. Finaliza com Vector Ingest
            await run_vector_ingest()

        logger.success("Job '{}' e orquestração finalizados com sucesso.", msg.action)

    except Exception as e:
        logger.error("Erro crítico na orquestração do job '{}': {}", msg.action, e)
        raise
