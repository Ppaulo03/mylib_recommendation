"""Protocol-like base client for ingest data sources."""

from abc import ABC, abstractmethod
from typing import Any


class IngestorAPIClient(ABC):
    """Abstract client contract used by ingest orchestrators."""

    @abstractmethod
    async def fetch(
        self, year: int, page: int, target_relevance: float = 0.0
    ) -> list[dict[str, Any]]:
        """Fetch one page of source items constrained by year and relevance threshold."""
        raise NotImplementedError("Subclasses devem implementar o método fetch.")
