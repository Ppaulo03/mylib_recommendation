"""Repository for media popularity recalculation and Qdrant sync."""

from pathlib import Path
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from shared.repositories.base import BaseRepository


class PopularityRepository(BaseRepository):
    """Repository for media popularity recalculation and Qdrant sync."""

    def __init__(self, session: AsyncSession) -> None:
        """Bind to an async SQLAlchemy session."""
        super().__init__(session, Path(__file__).parent / "queries")

    async def get_total_items(self) -> int:
        """Get total number of media items."""
        query = self._load_sql("get_total_items.sql")
        result = await self.session.execute(query)
        return result.scalar() or 0

    async def get_qdrant_payload_batch(
        self, cursor_id: Any = None, limit: int = 1000
    ) -> list[dict]:
        """Get a batch of media data for Qdrant synchronization."""
        query = self._load_sql("get_qdrant_payload_batch.sql")
        result = await self.session.execute(query, {"cursor_id": cursor_id, "limit": limit})
        return [dict(row) for row in result.mappings()]

    async def get_category_constants(self) -> list[dict]:
        """Calculate m and c constants for each category for popularity formula."""
        query = self._load_sql("get_category_constants.sql")
        result = await self.session.execute(query)
        return [dict(row) for row in result.mappings()]

    async def update_bayesian_batch(
        self,
        category: str,
        m: float,
        c: float,
        offset: int = 0,
        batch_size: int = 1000,
    ) -> dict:
        """Pass 1: compute Bayesian average and store in rating_adjusted using OFFSET pagination."""
        query = self._load_sql("update_bayesian_batch.sql")
        result = await self.session.execute(
            query,
            {
                "category": category,
                "m": m,
                "c": c,
                "offset": offset,
                "batch_size": batch_size,
            },
        )
        count = result.scalar() or 0
        return {"updated_count": count}

    async def get_category_count(self, category: str) -> int:
        """Return the current item count for a category."""
        query = self._load_sql("get_category_count.sql")
        result = await self.session.execute(
            query,
            {"category": category},
        )
        return int(result.scalar() or 0)

    async def normalize_popularity_batch(
        self,
        category: str,
        offset: int = 0,
        batch_size: int = 1000,
    ) -> dict:
        """Pass 2: normalize rating_adjusted to 0-100 using theoretical max (5.0 for 1-5 scale) using OFFSET pagination."""
        query = self._load_sql("normalize_popularity_batch.sql")
        result = await self.session.execute(
            query,
            {
                "category": category,
                "offset": offset,
                "batch_size": batch_size,
            },
        )
        count = result.scalar() or 0
        return {"updated_count": count}
