"""Utility to purge low-popularity media from Postgres and Qdrant."""

import argparse
import asyncio

import httpx
from loguru import logger
from sqlalchemy import text

from shared.database.connection import db_manager

from ..config import vector_ingest_settings
from ..errors import IngestTechnicalError

BATCH_SIZE = 2000


async def purge_low_popularity_items(threshold: int, dry_run: bool = False) -> None:
    """Delete media below threshold from Qdrant and Postgres in batches."""
    settings = vector_ingest_settings

    headers = {"Content-Type": "application/json"}
    if settings.QDRANT_API_KEY:
        headers["api-key"] = settings.QDRANT_API_KEY

    # Endpoint do Qdrant para apagar batches de IDs específicos
    deleter_url = f"{settings.QDRANT_URL.rstrip('/')}/collections/{settings.VECTOR_COLLECTION_NAME}/points/delete?wait=false"

    async with db_manager.get_session() as session:
        # Conta apenas itens que NÃO possuem interações de usuários
        count_sql = text(
            """
            SELECT COUNT(*) FROM public.medias m
            WHERE popularity < :threshold
            AND NOT EXISTS (
                SELECT 1 FROM public.user_interactions ui 
                WHERE ui.media_id = m.id
            );
        """
        )
        res = await session.execute(count_sql, {"threshold": threshold})
        total_targets = res.scalar_one()

        if total_targets == 0:
            logger.info(
                "Nenhum item detectado abaixo do limiar {} (ou todos possuem interações).",
                threshold,
            )
            return

        logger.warning(
            "Purga Seletiva: {} obras detectadas abaixo do corte definido (< {}) e sem interações.",
            total_targets,
            threshold,
        )

        if dry_run:
            logger.info(
                "Executando em DRY-RUN. Apenas mapeando e abortando antes da deleção mestre!"
            )
            return

        logger.info("Autorizando purga e inicializando API Qdrant!")

        async with httpx.AsyncClient() as client:
            total_deleted = 0

            while True:
                # Retorna os IDs alvos que não possuem interações
                fetch_sql = text(
                    """
                    SELECT id::text FROM public.medias m
                    WHERE popularity < :threshold 
                    AND NOT EXISTS (
                        SELECT 1 FROM public.user_interactions ui 
                        WHERE ui.media_id = m.id
                    )
                    ORDER BY id ASC
                    LIMIT :batch_size;
                """
                )
                res = await session.execute(
                    fetch_sql, {"threshold": threshold, "batch_size": BATCH_SIZE}
                )
                ids_to_delete = [row[0] for row in res.all()]

                if not ids_to_delete:
                    break

                # Remove do Qdrant primeiro para matar a busca visível
                try:
                    # Qdrant delete query payload
                    payload = {"points": ids_to_delete}
                    resp = await client.post(
                        deleter_url, headers=headers, json=payload, timeout=60.0
                    )
                    resp.raise_for_status()
                except Exception as e:
                    msg = "Qdrant API error (operation aborted to prevent data corruption)"
                    logger.error("{}: {}", msg, e)
                    raise IngestTechnicalError(msg) from e

                # Remove do Postgres
                delete_sql = text("DELETE FROM public.medias WHERE id = ANY(CAST(:ids AS uuid[]));")
                await session.execute(delete_sql, {"ids": ids_to_delete})
                await session.commit()

                total_deleted += len(ids_to_delete)
                logger.info(
                    "Progresso de Purga: {}/{} itens apagados ({:.1f}%)",
                    total_deleted,
                    total_targets,
                    (total_deleted / total_targets) * 100,
                )

        if total_deleted > 0:
            logger.success(
                "Purga completa! O banco de dados foi limpo de {} itens inúteis.",
                total_deleted,
            )


async def main() -> None:
    """CLI entrypoint for low-popularity purge operation."""
    parser = argparse.ArgumentParser("Massive Purger API")
    parser.add_argument(
        "--threshold",
        type=int,
        default=21,
        help="Deleta estritamente tudo com popularidade abaixo deste limiar numérico.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Simula a contagem, mas resguarda os dados.",
    )
    args = parser.parse_args()

    try:
        await purge_low_popularity_items(threshold=args.threshold, dry_run=args.dry_run)
    except IngestTechnicalError as e:
        logger.critical("Falha tecnica na purga: {}", e)
        raise
    finally:
        await db_manager.close()


if __name__ == "__main__":
    asyncio.run(main())
