"""Logic for translating pending media descriptions in batches."""

import asyncio
from typing import Any

from loguru import logger

from infrastructure.api_clients import TranslateClient
from shared.database.connection import db_manager

from ..repositories.translate_repo import TranslateRepository

# Global lock to ensure only one translation job runs at a time per worker instance
_TRANSLATION_LOCK = asyncio.Lock()


async def run_translation_job(super_batch_size: int = 100) -> dict[str, Any]:
    """Trigger a global translation run for all pending media descriptions using parallel batching."""
    if _TRANSLATION_LOCK.locked():
        logger.warning("Job de tradução já está em execução. Ignorando gatilho redundante.")
        return {"status": "already_running"}

    async with _TRANSLATION_LOCK:
        logger.info(f"Iniciando processamento global (Super Batch: {super_batch_size})...")
        translator = TranslateClient()
        total_translated = 0

        # Limites para estabilidade da API
        max_chars_per_request = 4000
        max_items_per_request = 20

        try:
            while True:
                async with db_manager.get_session() as session:
                    repo = TranslateRepository(session)
                    batch = await repo.get_untranslated_batch(limit=super_batch_size)

                if not batch:
                    break

                logger.info(f"Processando lote de {len(batch)} mídias...")

                # 1. Separa mídias que precisam de tradução das vazias
                to_translate = [
                    m for m in batch if m.description_text and m.description_text.strip()
                ]
                to_mark_only = [m for m in batch if m not in to_translate]

                # 2. Agrupamento dinâmico por tamanho real (caracteres)
                translate_chunks = []
                current_chunk = []
                current_chars = 0

                for m in to_translate:
                    text_len = len(m.description_text or "")
                    if (
                        current_chars + text_len > max_chars_per_request
                        or len(current_chunk) >= max_items_per_request
                    ) and current_chunk:
                        translate_chunks.append(current_chunk)
                        current_chunk = []
                        current_chars = 0

                    current_chunk.append(m)
                    current_chars += text_len

                if current_chunk:
                    translate_chunks.append(current_chunk)

                updates = []

                # 3. Executa as traduções em paralelo com logs detalhados
                async def _translate_and_map_chunk(
                    chunk: list[Any], chunk_idx: int
                ) -> list[dict[str, Any]]:
                    char_count = sum(len(m.description_text) for m in chunk)
                    logger.debug(
                        f"Processando chunk {chunk_idx}: {len(chunk)} itens, {char_count} chars"
                    )

                    texts = [m.description_text for m in chunk]
                    try:
                        translated_texts = await translator.translate_batch(
                            texts, target_lang="pb", source_lang="en"
                        )
                        if translated_texts is None:
                            logger.error(
                                f"Chunk {chunk_idx} falhou ({len(chunk)} itens, {char_count} chars): API retornou erro ou timeout."
                            )
                            return []

                        logger.success(
                            f"Chunk {chunk_idx} traduzido com sucesso ({char_count} chars)."
                        )
                        return [
                            {"b_id": m.id, "new_text": t}
                            for m, t in zip(chunk, translated_texts, strict=False)
                        ]
                    except Exception as e:  # noqa: BLE001
                        logger.error(f"Erro inesperado no chunk {chunk_idx}: {e}")
                        return []

                if translate_chunks:
                    results = await asyncio.gather(
                        *[_translate_and_map_chunk(c, i) for i, c in enumerate(translate_chunks)]
                    )
                    for chunk_updates in results:
                        updates.extend(chunk_updates)

                # 4. Adiciona mídias sem descrição para marcação direta
                for m in to_mark_only:
                    updates.append({"b_id": m.id, "new_text": m.description_text or ""})

                # 5. Persiste as atualizações em massa
                if updates:
                    async with db_manager.get_session() as session:
                        repo = TranslateRepository(session)
                        await repo.update_translated_batch(updates)

                # Prevenção de thundering herd se tudo falhar repetidamente
                if not updates and to_translate:
                    logger.critical(
                        "Nenhum item do lote pôde ser traduzido. Abortando job para proteção do servidor."
                    )
                    break

                total_translated += len(updates)
                logger.success(f"Progresso: {total_translated} mídias processadas neste ciclo.")

            if total_translated > 0:
                logger.success(f"Job de tradução finalizado com sucesso. Total: {total_translated}")
            else:
                logger.info("Nenhuma mídia pendente para tradução encontrada.")

        except Exception as e:  # noqa: BLE001
            logger.error(f"Erro crítico durante o job de tradução: {e}")
            return {"status": "error", "error": str(e)}
        else:
            return {"status": "success", "translated_count": total_translated}
