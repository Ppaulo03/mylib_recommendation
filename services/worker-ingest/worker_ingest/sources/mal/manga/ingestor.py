"""MAL manga ingestor."""

from shared.models.media import MediaType

from ....config import manga_ingest_settings
from .._shared import MALIngestBase
from .client import MALIngestMangaClient
from .mapper import map_manga_to_media


class MALIngestorManga(MALIngestBase):
    """MyAnimeList manga ingestor."""

    def __init__(self, enable_profiling: bool = False) -> None:
        """Wire MAL manga config, client and mapper into the base ingestor."""
        client = MALIngestMangaClient()
        super().__init__(
            config=manga_ingest_settings,
            client=client,
            media_type=MediaType.manga,
            genre_func=lambda details: list(
                set(
                    [genre.get("name") for genre in details.get("genres", [])]
                    + [theme.get("name") for theme in details.get("themes", [])]
                )
            ),
            relevance_func=lambda details: details.get("scored_by", 0) or 0,
            mapper_func=map_manga_to_media,
            enable_profiling=enable_profiling,
        )
