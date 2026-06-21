"""Shared base classes and constants for MAL anime and manga ingestors."""

from typing import Any

from ...core.base_client import IngestorAPIClient
from ...core.base_ingestor import Ingestor
from ...errors import (  # noqa: F401 — re-exported for submodules
    IngestBusinessError,
    IngestTechnicalError,
)

PROCESSED_MAL_IDS: set[int] = set()

MAL_RATING_MAP = {
    "G": "L",
    "PG": "10",
    "PG-13": "12",
    "R": "16",
    "R+": "18",
    "RX": "18",
}


def normalize_mal_rating(mal_rating_str: str) -> str:
    """Normalize MAL content rating string to standard code."""
    if not mal_rating_str or mal_rating_str.lower() == "none":
        return "N/A"
    sigla = mal_rating_str.strip().split(" ")[0]
    if not sigla:
        return "N/A"
    return MAL_RATING_MAP.get(sigla, "N/A")


class MALIngestClient(IngestorAPIClient):
    """Base MyAnimeList API client for fetching anime/manga data."""

    def __init__(self, enable_profiling: bool = False) -> None:
        from infrastructure.api_clients import MALClient

        self.client = MALClient()
        super().__init__()

    async def fetch(
        self, year: int, page: int, target_relevance: float = 0.0
    ) -> list[dict[str, Any]]:
        return await self.fetch_discover(year, page, target_relevance)

    async def fetch_discover(
        self, year: int, page: int, target_relevance: float = 0.0
    ) -> list[dict[str, Any]]:
        return []

    async def fetch_anime_details(self, anime_id: int) -> dict[str, Any]:
        endpoint = f"anime/{anime_id}/full"
        response = await self.client.get(endpoint)
        return response.get("data", {})


class MALIngestBase(Ingestor):
    """Base MAL ingestor orchestrating the common anime/manga ingestion workflow."""

    async def run(self, force_active_only: bool = False) -> None:
        from loguru import logger

        should_backfill = self.config.BACKFILL_ENABLED and not force_active_only
        year = self.config.current_year - self.config.ACTIVE_WINDOW_YEARS + 1
        if should_backfill:
            year = self.config.START_YEAR_HISTORICAL

        target_relevance = (
            self.config.RELEVANCE_ACTIVE_YEAR
            if not should_backfill
            else self.config.RELEVANCE_HISTORICAL_YEAR
        )
        logger.info(
            "Starting ingestion for {}. Start Year: {}, Target Relevance: {}",
            self.media_type.value.upper(),
            year,
            target_relevance,
        )
        await self.ingest(year, target_relevance)
