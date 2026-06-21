"""TMDB movie ingestor."""

from shared.database.base import MediaType

from ....config import movie_ingest_settings
from ....core.base_ingestor import Ingestor
from .client import TMDBIngestMovieClient
from .mapper import map_movie_to_media


class TMDBMovieIngestor(Ingestor):
    """TMDB ingestor for movie ingestion."""

    def __init__(self, enable_profiling: bool = False) -> None:
        """Wire TMDB movie config, client and mapper into the base ingestor."""
        super().__init__(
            config=movie_ingest_settings,
            client=TMDBIngestMovieClient(),
            media_type=MediaType.movie,
            genre_func=lambda details: [genre["name"] for genre in details.get("genres", [])],
            relevance_func=lambda details: details.get("vote_count", 0),
            mapper_func=map_movie_to_media,
            map_max_concurrency=10,
            enable_profiling=enable_profiling,
        )
