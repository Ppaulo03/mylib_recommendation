"""TMDB series ingestor."""

from shared.database.base import MediaType

from ....config import series_ingest_settings
from ....core.base_ingestor import Ingestor
from .client import TMDBIngestSeriesClient
from .mapper import map_series_to_media


class TMDBSeriesIngestor(Ingestor):
    """TMDB ingestor for TV series ingestion."""

    def __init__(self, enable_profiling: bool = False) -> None:
        """Wire TMDB series config, client and mapper into the base ingestor."""
        super().__init__(
            config=series_ingest_settings,
            client=TMDBIngestSeriesClient(),
            media_type=MediaType.series,
            genre_func=lambda details: [genre["name"] for genre in details.get("genres", [])],
            relevance_func=lambda details: details.get("vote_count", 0),
            mapper_func=map_series_to_media,
            map_max_concurrency=10,
            enable_profiling=enable_profiling,
        )
