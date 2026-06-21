"""MAL API client for anime discovery."""

from typing import Any

from .._shared import MALIngestClient


class MALIngestAnimeClient(MALIngestClient):
    """MyAnimeList API client specialized for anime discovery."""

    async def fetch_discover(
        self, year: int, page: int, target_relevance: float = 0.0
    ) -> list[dict[str, Any]]:
        """Fetch TV and ONA anime sorted by score for the given year and page."""
        endpoint = "anime"
        params = {
            "order_by": "score",
            "sort": "desc",
            "page": page + 1,
            "start_date": f"{year}-01-01",
        }
        response_tv = await self.client.get(endpoint, params=params | {"type": "tv"})
        response_ona = await self.client.get(endpoint, params=params | {"type": "ona"})
        return response_tv.get("data", []) + response_ona.get("data", [])
