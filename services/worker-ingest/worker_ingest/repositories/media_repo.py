"""Media repository adapter for worker ingest and vector indexing."""

import json
from datetime import datetime
from pathlib import Path
from typing import Any
from uuid import UUID

from sqlalchemy import func, update
from sqlalchemy.ext.asyncio import AsyncSession

from shared.models.media import Media
from shared.repositories.base import BaseRepository
from shared.schemas.media import MediaCreate


class IngestMediaRepository(BaseRepository):
    """Persist and update media data consumed by ingest workers."""

    def __init__(self, session: AsyncSession) -> None:
        """Initialize repository with an async SQLAlchemy session."""
        super().__init__(session, Path(__file__).parent / "queries")

    async def upsert_medias_batch(self, medias: list[MediaCreate]) -> dict[str, UUID]:
        """Faz o upsert de várias mídias e retorna mapa {slug: id}."""
        if not medias:
            return {}

        unique_medias_dict = {}
        for m in medias:
            identity_key = (m.title_primary, m.release_year, m.category)
            unique_medias_dict[identity_key] = m

        unique_medias: list[MediaCreate] = list(unique_medias_dict.values())
        unique_medias_dict = {m.slug: m for m in unique_medias}
        unique_medias = list(unique_medias_dict.values())

        slugs = [m.slug for m in unique_medias]
        categories = [
            m.category.value if hasattr(m.category, "value") else str(m.category)
            for m in unique_medias
        ]
        titles = [m.title_primary for m in unique_medias]
        is_translated = [m.is_translated for m in unique_medias]
        descriptions = [m.description_text or "" for m in unique_medias]
        years = [m.release_year for m in unique_medias]
        images = [m.image_url for m in unique_medias]
        ratings = [float(m.rating_avg) for m in unique_medias]
        num_ratings = [int(m.num_ratings) for m in unique_medias]
        content_ratings = [m.content_rating for m in unique_medias]

        metadatas = [json.dumps(m.metadata) for m in unique_medias]
        alt_titles = [json.dumps(m.alternative_titles) for m in unique_medias]
        external_ids = [json.dumps(m.external_ids) for m in unique_medias]

        query = self._load_sql("upsert_medias_batch.sql")

        response = await self.session.execute(
            query,
            {
                "categories": categories,
                "slugs": slugs,
                "titles": titles,
                "is_translated": is_translated,
                "descriptions": descriptions,
                "years": years,
                "images": images,
                "ratings": ratings,
                "num_ratings": num_ratings,
                "metadatas": metadatas,
                "alt_titles": alt_titles,
                "content_ratings": content_ratings,
                "external_ids": external_ids,
            },
        )

        result = response.all()
        return {slug: id for slug, id in result}

    async def link_media_genres_batch(self, links: list[dict[str, UUID]]) -> None:
        """Vincula mídias e gêneros em massa usando `unnest` para performance."""
        if not links:
            return

        m_ids = [str(link["m_id"]) for link in links]
        g_ids = [str(link["g_id"]) for link in links]

        query = self._load_sql("link_media_genres_batch.sql")

        await self.session.execute(query, {"m_ids": m_ids, "g_ids": g_ids})

    async def list_medias_for_vector_indexing_unindexed(
        self,
        limit: int,
        since_date: datetime | None = None,
    ) -> list[dict[str, Any]]:
        """
        List medias that haven't been indexed yet or were indexed before a certain date.

        Must be translated to be indexed.
        """
        # This query can scan many rows on managed DBs with strict statement_timeout.
        # Increase timeout for this transaction and avoid expensive ordering.
        print(since_date)
        from sqlalchemy import text

        await self.session.execute(text("SET LOCAL statement_timeout = '120s'"))

        query = text("""
            SELECT
                id,
                slug,
                category::text AS category,
                title_primary,
                description_text,
                image_url,
                release_year,
                rating_avg,
                rating_adjusted,
                num_ratings,
                popularity,
                content_rating,
                updated_at,
                created_at
            FROM public.medias
            WHERE 
                is_translated = true
                AND (
                    vector_indexed_at IS NULL 
                    OR (CAST(:since_date AS timestamptz) IS NOT NULL AND vector_indexed_at < CAST(:since_date AS timestamptz))
                )
            LIMIT :limit
            """)
        response = await self.session.execute(
            query,
            {"limit": limit, "since_date": since_date},
        )

        rows = response.mappings().all()
        medias: list[dict[str, Any]] = []
        for row in rows:
            media = dict(row)
            if media.get("rating_avg") is not None:
                media["rating_avg"] = float(media["rating_avg"])
            if media.get("rating_adjusted") is not None:
                media["rating_adjusted"] = float(media["rating_adjusted"])
            medias.append(media)

        return medias

    async def mark_medias_as_vector_indexed(
        self,
        media_ids: list[str],
    ) -> None:
        """Mark medias as successfully indexed in Qdrant vector DB."""
        if not media_ids:
            return

        # Convert string IDs to UUID objects
        uuid_ids = [UUID(id_str) for id_str in media_ids]

        # Use ORM instead of raw SQL to avoid asyncpg parameter issues
        stmt = update(Media).where(Media.id.in_(uuid_ids)).values(vector_indexed_at=func.now())
        await self.session.execute(stmt)
        await self.session.commit()
