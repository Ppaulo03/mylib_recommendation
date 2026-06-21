"""IGDB ingest client adapter."""

from datetime import datetime
from typing import Any

from infrastructure.api_clients import IGDBClient

from ...config import game_ingest_settings
from ...core.base_client import IngestorAPIClient


class IGDBIngestorClient(IngestorAPIClient):
    """Fetch paginated IGDB game data for ingest."""

    page_limit = game_ingest_settings.PAGE_LIMIT

    def __init__(self) -> None:
        """Initialize IGDB API client wrapper."""
        self.client = IGDBClient()

    async def fetch(
        self, year: int, page: int, target_relevance: float = 0.0
    ) -> list[dict[str, Any]]:
        """Fetch one IGDB page constrained by the given year window."""
        start_year = int(datetime(year, 1, 1).timestamp())
        end_year = int(datetime(year, 12, 31).timestamp())

        offset = page * self.page_limit
        endpoint = "games"
        query = f"""
        fields name, alternative_names.name, first_release_date, summary, 
                genres.name, themes.name, total_rating, total_rating_count,
                cover.url, slug, url, platforms.name, involved_companies.company.name,
                involved_companies.developer, age_ratings.organization, 
                age_ratings.rating_category.rating;

        where first_release_date >= {start_year} & 
              first_release_date <= {end_year} & 
              game_type = (0, 8, 9); 

        sort total_rating_count desc;
        limit {self.page_limit};
        offset {offset};
        """

        response = await self.client.post(endpoint=endpoint, data=query)
        return response if isinstance(response, list) else []
