"""TMDB API client for TV series discovery and details."""

from typing import Any

from .._shared import TMDBBaseClient


class TMDBIngestSeriesClient(TMDBBaseClient):
    """TMDB API client specialized for TV series discovery and details."""

    async def fetch_discover(self, year: int, page: int = 1) -> list[dict[str, Any]]:
        """Fetch TV series sorted by vote count for the given year, excluding reality/news/talk."""
        params = {
            "first_air_date_year": year,
            "page": page,
            "sort_by": "vote_count.desc",
            "without_keywords": "210024",
            "without_genres": "10764,10767,10763,10766,210024",
        }
        response = await self.client.get("discover/tv", params=params)
        return response.get("results", [])

    async def fetch_details(self, item_id: int) -> dict[str, Any]:
        """Fetch full series details including credits, content ratings, keywords and translations."""
        params = {"append_to_response": "credits,content_ratings,translations,keywords"}
        return await self.client.get(f"tv/{item_id}", params=params)
