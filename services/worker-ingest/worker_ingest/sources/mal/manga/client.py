"""MAL API client for manga discovery."""

from typing import Any

from .._shared import MALIngestClient


class MALIngestMangaClient(MALIngestClient):
    """MyAnimeList API client specialized for manga discovery."""

    async def fetch_discover(
        self, year: int, page: int, target_relevance: float = 0.0
    ) -> list[dict[str, Any]]:
        """Fetch manga sorted by score for the given year and page."""
        endpoint = "manga"
        params = {
            "order_by": "score",
            "sort": "desc",
            "page": page + 1,
            "start_date": f"{year}-01-01",
        }
        response = await self.client.get(endpoint, params=params)
        return response.get("data", [])
