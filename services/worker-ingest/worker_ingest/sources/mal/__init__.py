"""MyAnimeList ingestor package for anime and manga data ingestion."""

from .anime import MALIngestorAnime
from .manga import MALIngestorManga

__all__ = ["MALIngestorAnime", "MALIngestorManga"]
