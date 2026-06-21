"""Genre repository adapter for worker ingest flows."""

from pathlib import Path
from uuid import UUID

from slugify import slugify
from sqlalchemy.ext.asyncio import AsyncSession

from shared.repositories.base import BaseRepository


class GenreRepository(BaseRepository):
    """Persist and resolve genres used during ingest."""

    def __init__(self, session: AsyncSession) -> None:
        """Initialize repository with an async SQLAlchemy session."""
        super().__init__(session, Path(__file__).parent / "queries")

    async def ensure_genres_batch(self, names: list[str], media_type: str) -> dict[str, UUID]:
        """Garante a existência de múltiplos gêneros e retorna mapa {slug: id}."""
        if not names:
            return {}

        slugs = [f"{media_type}-{slugify(n)}" for n in names]
        query = self._load_sql("ensure_genres_batch.sql")
        result = await self.session.execute(
            query,
            {
                "names": names,
                "slugs": slugs,
                "scopes": ["specific"] * len(names),
                "types": [media_type] * len(names),
            },
        )

        rows = result.all()
        return {row[0]: row[1] for row in rows}
