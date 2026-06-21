"""TMDB client wrapper used by ingest workers."""

from .base import APIBaseClient
from .config import get_api_settings


class TMDBClient(APIBaseClient):
    """Client adapter for TheMovieDB API."""

    def __init__(self) -> None:
        """Initialize TMDB client with bearer token authentication."""
        if hasattr(self, "_initialized"):
            return

        settings = get_api_settings()
        api_key = settings.TMDB_API_KEY.get_secret_value()
        super().__init__(
            base_url="https://api.themoviedb.org/3",
            params={"language": "pt-BR"},
            headers={
                "Authorization": f"Bearer {api_key}",
                "Accept": "application/json",
            },
            max_concurrent=20,
        )
