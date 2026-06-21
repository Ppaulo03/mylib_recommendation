"""Repository for media translation operations."""

from pathlib import Path
from typing import Any

from sqlalchemy import Table, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from shared.models.media import Media
from shared.repositories.base import BaseRepository


class TranslateRepository(BaseRepository):
    """Handles persistence for media translation status and text updates."""

    def __init__(self, session: AsyncSession) -> None:
        """Initialize repository with an async SQLAlchemy session."""
        # This repository doesn't use external SQL files for now as it uses ORM
        super().__init__(session, Path(__file__).parent)

    async def get_pending_translations_count(self) -> int:
        """Return the total number of items waiting for translation."""
        stmt = select(func.count()).select_from(Media).where(Media.is_translated.is_(False))
        result = await self.session.execute(stmt)
        return result.scalar() or 0

    async def get_untranslated_batch(self, limit: int = 100) -> list[Media]:
        """Fetch a batch of items that need translation (all items where is_translated is False)."""
        stmt = select(Media).where(Media.is_translated.is_(False)).limit(limit)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def update_translated_batch(self, updates: list[dict[str, Any]]) -> None:
        """Update multiple media descriptions and marks them as translated."""
        if not updates:
            return

        from sqlalchemy import bindparam

        # Use Core bulk update to avoid ORM PK mapping constraints in batch updates.
        media_table: Table = Media.__table__  # type: ignore[assignment]
        stmt = (
            update(media_table)
            .where(media_table.c.id == bindparam("b_id"))
            .values(
                description_text=bindparam("new_text"),
                is_translated=True,
                updated_at=func.now(),
            )
        )
        await self.session.execute(stmt, updates)
        await self.session.commit()
