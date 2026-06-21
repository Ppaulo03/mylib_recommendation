"""MAL anime ingestor."""

from shared.models.media import MediaType

from ....config import anime_ingest_settings
from .._shared import MALIngestBase
from .client import MALIngestAnimeClient
from .mapper import map_anime_to_media


class MALIngestorAnime(MALIngestBase):
    """MyAnimeList anime ingestor."""

    def __init__(self, enable_profiling: bool = False) -> None:
        """Wire MAL anime config, client and mapper into the base ingestor."""
        client = MALIngestAnimeClient()
        super().__init__(
            config=anime_ingest_settings,
            client=client,
            media_type=MediaType.anime,
            genre_func=lambda details: list(
                set(
                    [genre.get("name") for genre in details.get("genres", [])]
                    + [theme.get("name") for theme in details.get("themes", [])]
                )
            ),
            relevance_func=lambda details: details.get("scored_by", 0) or 0,
            mapper_func=map_anime_to_media,
            map_max_concurrency=1,
            enable_profiling=enable_profiling,
        )
