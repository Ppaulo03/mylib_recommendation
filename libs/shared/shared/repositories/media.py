from sqlalchemy.ext.asyncio import AsyncSession

from shared.schemas.media import MediaDetail, MediaDetailResponse, MediaSearch

from .base import BaseRepository


class MediaRepository(BaseRepository):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, "media")

    async def search_medias(
        self,
        query_str: str,
        category: str | None,
        limit: int,
        offset: int,
    ) -> MediaSearch:
        sql = self._load_sql("search_medias.sql")
        result = await self.session.execute(
            sql,
            {"query_str": query_str, "category": category, "limit": limit, "offset": offset},
        )
        rows = result.mappings().all()
        total = int(rows[0]["total_count"]) if rows else 0
        from shared.schemas.media import Media as MediaSchema

        return MediaSearch(
            items=[
                MediaSchema.model_validate(
                    {
                        "id": r["id"],
                        "title_primary": r["title_primary"],
                        "category": r["category"],
                        "image_url": r["image_url"],
                    }
                )
                for r in rows
            ],
            total=total,
        )

    async def get_media_by_id(self, media_id: str) -> MediaDetailResponse:
        sql = self._load_sql("get_media.sql")
        result = await self.session.execute(sql, {"media_id": media_id})
        rows = result.mappings().all()
        items = [MediaDetail.model_validate(dict(r)) for r in rows]
        return MediaDetailResponse(items=items, total=len(items))
