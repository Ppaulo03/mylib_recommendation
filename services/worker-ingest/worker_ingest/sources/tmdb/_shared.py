"""Shared base client and constants for TMDB movie and series ingestors."""

import asyncio
from abc import ABC, abstractmethod
from typing import Any

from loguru import logger

from ...core.base_client import IngestorAPIClient

TMDB_IMAGE_BASE = "https://image.tmdb.org/t/p/w500"

RATING_MAP = {
    "US": {"G": "L", "PG": "10", "PG-13": "12", "R": "16", "NC-17": "18"},
    "GB": {"U": "L", "PG": "10", "12A": "12", "12": "12", "15": "16", "18": "18"},
    "PT": {
        "Públicos": "L",
        "M/3": "L",
        "M/6": "10",
        "M/12": "12",
        "M/14": "14",
        "M/16": "16",
        "M/18": "18",
    },
}


def _build_slug(title: str, year: int | None, tmdb_id: int) -> str:
    from slugify import slugify

    slug_base = slugify(title)
    return f"{slug_base}-{year}-{tmdb_id}" if year else f"{slug_base}-{tmdb_id}"


def _normalize_rating(rating: str, country_code: str) -> str:
    if not rating:
        return "N/A"
    rating = rating.upper().strip()
    if country_code == "BR":
        return "".join(c for c in rating if c.isalnum())
    return RATING_MAP.get(country_code, {}).get(rating, "N/A")


class TMDBBaseClient(IngestorAPIClient, ABC):
    """Abstract base client for TMDB API operations."""

    def __init__(self) -> None:
        from infrastructure.api_clients import TMDBClient

        self.client = TMDBClient()

    @abstractmethod
    async def fetch_discover(self, year: int, page: int) -> list[dict[str, Any]]:
        """Fetch discovered items for pagination."""
        ...

    @abstractmethod
    async def fetch_details(self, item_id: int) -> dict[str, Any]:
        """Fetch detailed information for a media item."""
        ...

    async def fetch(
        self, year: int, page: int, target_relevance: float = 0.0
    ) -> list[dict[str, Any]]:
        current_page = page + 1
        basic_medias = await self.fetch_discover(year, current_page)
        if not basic_medias:
            return []

        # Pré-filtro: evita N+1 para itens que já sabemos serem irrelevantes
        relevant_medias = [m for m in basic_medias if m.get("vote_count", 0) >= target_relevance]

        if not relevant_medias:
            return []

        detail_tasks = [self.fetch_details(m["id"]) for m in relevant_medias]
        results = await asyncio.gather(*detail_tasks, return_exceptions=True)

        final_data = []
        for i, res in enumerate(results):
            if isinstance(res, Exception):
                logger.error(
                    "Erro ao buscar detalhes do item {}: {}",
                    relevant_medias[i].get("id"),
                    res,
                )
                continue
            if res:
                final_data.append(res)
        return final_data
