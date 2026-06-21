"""Popularity score recalculation and Qdrant payload synchronization utilities."""

import argparse
import asyncio
import json
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any
from uuid import UUID

import httpx
from loguru import logger
from sqlalchemy import text

from shared.database.connection import db_manager

from ..config import vector_ingest_settings
from ..core.async_utils import run_sync_in_thread
from ..errors import IngestTechnicalError
from ..repositories.popularity_repo import PopularityRepository

# --- Caminhos de Log ---
LOG_DIR = Path(__file__).resolve().parents[3] / "logs"
CONSTANTS_OUTPUT_PATH = LOG_DIR / "popularity_constants.json"
QDRANT_SYNC_CHECKPOINT_PATH = LOG_DIR / "popularity_qdrant_checkpoint.json"
QDRANT_SYNC_DEADLETTER_PATH = LOG_DIR / "popularity_qdrant_deadletter.jsonl"
DB_RECALCULATE_CHECKPOINT_PATH = LOG_DIR / "popularity_recalculate_checkpoint.json"

# --- Configurações ---
DB_FETCH_BATCH_SIZE = 2000
QDRANT_OPERATION_BATCH_SIZE = 500
DB_RECALCULATE_BATCH_SIZE = 10000
MAX_RETRY_ATTEMPTS = 5
BASE_RETRY_SECONDS = 2.0
QDRANT_CONCURRENCY_LIMIT = 5

# --- Funções Utilitárias ---


def _to_json_value(value: Any) -> Any:
    if isinstance(value, dict):
        return {k: _to_json_value(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_to_json_value(v) for v in value]
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, UUID):
        return str(value)
    if hasattr(value, "value"):
        return value.value
    return value


def _sync_load_json_safe(path: Path, default: dict) -> dict:
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (ValueError, OSError) as e:
        logger.warning("Falha ao carregar {}: {}", path.name, e)
        return default


async def _load_json_safe(path: Path, default: dict) -> dict:
    return await run_sync_in_thread(_sync_load_json_safe, path, default)


def _sync_save_checkpoint(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)

    def _default(obj: Any) -> str:
        from uuid import UUID

        if isinstance(obj, UUID):
            return str(obj)
        msg = f"Object of type {type(obj).__name__} is not JSON serializable"
        raise TypeError(msg)

    path.write_text(
        json.dumps(
            {**data, "updated_at": datetime.now(UTC).isoformat()},
            indent=2,
            default=_default,
        )
    )


async def _save_checkpoint(path: Path, data: dict) -> None:
    await run_sync_in_thread(_sync_save_checkpoint, path, data)


async def _run_with_retries(op_name: str, fn: Callable[[], Awaitable[Any]]) -> Any:
    wait = BASE_RETRY_SECONDS
    for attempt in range(1, MAX_RETRY_ATTEMPTS + 1):
        try:
            return await fn()
        except Exception as e:
            if attempt == MAX_RETRY_ATTEMPTS:
                msg = f"{op_name} failed after {MAX_RETRY_ATTEMPTS} attempts"
                raise IngestTechnicalError(msg) from e
            logger.warning(
                "{} falhou ({}/{}). Retry em {}s... Erro: {}",
                op_name,
                attempt,
                MAX_RETRY_ATTEMPTS,
                wait,
                e,
            )
            await asyncio.sleep(wait)
            wait = min(wait * 2, 30)


# --- Lógica Principal: Qdrant Sync ---


async def _push_to_qdrant(client: httpx.AsyncClient, settings: Any, medias: list[dict]) -> None:
    headers = {"Content-Type": "application/json"}
    if settings.QDRANT_API_KEY:
        headers["api-key"] = settings.QDRANT_API_KEY

    # wait=false by default now (removed wait query param)
    endpoint = f"{settings.QDRANT_URL.rstrip('/')}/collections/{settings.VECTOR_COLLECTION_NAME}/points/batch"

    operations = [
        {
            "set_payload": {
                "payload": {k: _to_json_value(v) for k, v in m.items() if k != "id"},
                "points": [str(m["id"])],
            }
        }
        for m in medias
    ]

    resp = await client.post(
        endpoint, headers=headers, json={"operations": operations}, timeout=120.0
    )
    resp.raise_for_status()


def _sync_append_deadletter(ids: list, reason: str) -> None:
    with QDRANT_SYNC_DEADLETTER_PATH.open("a") as f:
        f.write(json.dumps({"ts": datetime.now().isoformat(), "ids": ids, "reason": reason}) + "\n")


async def _append_deadletter(ids: list, reason: str) -> None:
    await run_sync_in_thread(_sync_append_deadletter, ids, reason)


async def sync_qdrant_payloads() -> None:
    """Synchronize media popularity scores to Qdrant with retry logic."""
    settings = vector_ingest_settings
    logger.info("Iniciando sincronização com Qdrant...")

    cp = await _load_json_safe(
        QDRANT_SYNC_CHECKPOINT_PATH, {"cursor_id": None, "processed": 0, "failed": 0}
    )
    cursor_id, total_proc, total_fail = (
        cp.get("cursor_id"),
        cp.get("processed", 0),
        cp.get("failed", 0),
    )

    semaphore = asyncio.Semaphore(QDRANT_CONCURRENCY_LIMIT)

    async def _bounded_push(chk: list[dict]) -> None:
        async with semaphore:
            return await _run_with_retries(
                "qdrant_push", lambda: _push_to_qdrant(client, settings, chk)
            )

    async with db_manager.get_session() as session, httpx.AsyncClient() as client:
        repo = PopularityRepository(session)
        total_items = await repo.get_total_items()
        while True:
            rows = await repo.get_qdrant_payload_batch(
                cursor_id=cursor_id, limit=DB_FETCH_BATCH_SIZE
            )
            if not rows:
                break

            chunks = [
                rows[i : i + QDRANT_OPERATION_BATCH_SIZE]
                for i in range(0, len(rows), QDRANT_OPERATION_BATCH_SIZE)
            ]
            tasks = [_bounded_push(chunk) for chunk in chunks]

            results = await asyncio.gather(*tasks, return_exceptions=True)

            for chunk, res in zip(chunks, results, strict=False):
                if isinstance(res, Exception):
                    total_fail += len(chunk)
                    await _append_deadletter([str(m["id"]) for m in chunk], str(res))

            total_proc += len(rows)
            cursor_id = str(rows[-1]["id"])
            await _save_checkpoint(
                QDRANT_SYNC_CHECKPOINT_PATH,
                {"cursor_id": cursor_id, "processed": total_proc, "failed": total_fail},
            )
            logger.info(
                "Progresso Qdrant: {}/{} (Falhas: {})",
                total_proc,
                total_items,
                total_fail,
            )

    if QDRANT_SYNC_CHECKPOINT_PATH.exists():
        await run_sync_in_thread(QDRANT_SYNC_CHECKPOINT_PATH.unlink)
    logger.success("Sincronização Qdrant concluída.")


# --- Lógica Principal: DB Recalculate ---


async def recalculate_popularity_by_category(
    use_cached: bool = False, skip_sync: bool = False
) -> None:
    """
    Recalculate media popularity scores by category based on ratings.

    Args:
        use_cached: If True, use cached popularity constants from previous run.
        skip_sync: If True, do not synchronize payloads with Qdrant at the end.

    """
    async with db_manager.get_session() as session:
        await session.execute(text("SET statement_timeout = '0'"))

        repo = PopularityRepository(session)
        if use_cached:
            cp_data = await _load_json_safe(CONSTANTS_OUTPUT_PATH, {})
            constants = cp_data.get("constants", [])
        else:
            logger.info("Calculando novas constantes por categoria...")
            constants = await repo.get_category_constants()
            await _save_checkpoint(
                CONSTANTS_OUTPUT_PATH,
                {"constants": [_to_json_value(c) for c in constants]},
            )

        if use_cached:
            cp = await _load_json_safe(DB_RECALCULATE_CHECKPOINT_PATH, {"idx": 0, "offset": 0})
        else:
            cp = {"idx": 0, "offset": 0}

        for i, row in enumerate(constants):
            if i < cp.get("idx", 0):
                continue

            cat = row["category"]
            m, c = float(row["m"]), float(row["c"])
            total_cat_items = await repo.get_category_count(category=cat)

            logger.info(
                "Iniciando recálculo para a categoria: '{}' ({}/{} - Total: {} itens)...",
                cat,
                i + 1,
                len(constants),
                total_cat_items,
            )

            # Pass 1: Bayesian average -> rating_adjusted
            offset = cp.get("offset", 0) if i == cp.get("idx", 0) else 0
            cat_updated = 0
            while offset < total_cat_items:
                batch_data = await repo.update_bayesian_batch(
                    category=cat,
                    m=m,
                    c=c,
                    offset=offset,
                    batch_size=DB_RECALCULATE_BATCH_SIZE,
                )
                if batch_data["updated_count"] == 0:
                    break
                offset += batch_data["updated_count"]
                cat_updated += batch_data["updated_count"]
                await session.commit()
                await _save_checkpoint(DB_RECALCULATE_CHECKPOINT_PATH, {"idx": i, "offset": offset})
                pct = (cat_updated / max(1, total_cat_items)) * 100
                logger.info(
                    "Progresso Bayesian [{}]: {}/{} itens ({:.1f}%) concluídos...",
                    cat,
                    cat_updated,
                    total_cat_items,
                    pct,
                )

            # Pass 2: normalize rating_adjusted to 0-100 -> popularity
            logger.info("Normalizando '{}'", cat)
            offset = 0
            cat_normalized = 0
            while offset < total_cat_items:
                batch_data = await repo.normalize_popularity_batch(
                    category=cat,
                    offset=offset,
                    batch_size=DB_RECALCULATE_BATCH_SIZE,
                )
                if batch_data["updated_count"] == 0:
                    break
                offset += batch_data["updated_count"]
                cat_normalized += batch_data["updated_count"]
                await session.commit()

            logger.success(
                "Categoria '{}' finalizada: {} Bayesian, {} normalizados.",
                cat,
                cat_updated,
                cat_normalized,
            )

        if DB_RECALCULATE_CHECKPOINT_PATH.exists():
            await run_sync_in_thread(DB_RECALCULATE_CHECKPOINT_PATH.unlink)

    if not skip_sync:
        await sync_qdrant_payloads()


async def main() -> None:
    """Run main entry point for popularity recalculation workflow."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--use-cached-constants", action="store_true")
    args = parser.parse_args()
    try:
        await recalculate_popularity_by_category(args.use_cached_constants)
    except IngestTechnicalError as e:
        logger.critical("Falha técnica no recálculo de popularidade: {}", e)
        raise
    except Exception as e:
        logger.critical("Falha técnica inesperada no recálculo de popularidade: {}", e)
        msg = "Falha inesperada no recálculo de popularidade"
        raise IngestTechnicalError(msg) from e
    finally:
        await db_manager.close()


if __name__ == "__main__":
    asyncio.run(main())
