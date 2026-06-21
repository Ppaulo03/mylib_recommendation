"""TMDB API client for movie discovery and details."""

from typing import Any

from .._shared import TMDBBaseClient


class TMDBIngestMovieClient(TMDBBaseClient):
    """TMDB API client specialized for movie discovery and details."""

    async def fetch_discover(self, year: int, page: int = 1) -> list[dict[str, Any]]:
        """Fetch movies sorted by vote count for the given year and page."""
        params = {
            "primary_release_year": year,
            "page": page,
            "sort_by": "vote_count.desc",
        }
        response = await self.client.get("discover/movie", params=params)
        return response.get("results", [])

    async def fetch_details(self, item_id: int) -> dict[str, Any]:
        """Fetch full movie details including credits, release dates and translations."""
        params = {"append_to_response": "credits,release_dates,translations"}
        return await self.client.get(f"movie/{item_id}", params=params)
