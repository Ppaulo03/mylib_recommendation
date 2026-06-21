"""
Entry point for running ingest jobs directly (no RabbitMQ required).

Usage:
    uv run --package worker-ingest python -m worker_ingest [action] [--active-only]

Actions:
    all             Run all sources → translate → vector index (default)
    tmdb-movie      TMDB movies only
    tmdb-series     TMDB series only
    igdb            IGDB games only
    mal-anime       MAL anime only
    mal-manga       MAL manga only
    translate       Translate all pending synopses
    popularity      Recalculate popularity scores and sync to Qdrant
    purge           Purge low-popularity items from the database
    vector          Generate/update vector embeddings in Qdrant
"""

import argparse
import asyncio

from infrastructure.observability.logger import setup_global_logger

ACTIONS = {
    "all": "run_ingestors",
    "tmdb-movie": "run_source_tmdb_movie",
    "tmdb-series": "run_source_tmdb_series",
    "igdb": "run_source_igdb",
    "mal-anime": "run_source_mal_anime",
    "mal-manga": "run_source_mal_manga",
    "translate": "run_translate",
    "popularity": "run_recalculate_popularity",
    "purge": "run_purge_popularity",
    "vector": "run_vector_ingest",
}

ACCEPTS_ACTIVE_ONLY = {"all", "tmdb-movie", "tmdb-series", "igdb", "mal-anime", "mal-manga"}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run ingest jobs directly")
    parser.add_argument(
        "action",
        nargs="?",
        default="all",
        choices=list(ACTIONS),
        help="Job to run (default: all)",
    )
    parser.add_argument(
        "--active-only",
        action="store_true",
        help="Only ingest media from the active window (last ~2 years)",
    )
    return parser.parse_args()


async def main() -> None:
    args = parse_args()
    setup_global_logger(service_name=f"ingest:{args.action}")

    import worker_ingest.main as ingest

    fn = getattr(ingest, ACTIONS[args.action])

    if args.action in ACCEPTS_ACTIVE_ONLY:
        await fn(force_active_only=args.active_only)
    else:
        await fn()

    await ingest.cleanup()


if __name__ == "__main__":
    asyncio.run(main())
