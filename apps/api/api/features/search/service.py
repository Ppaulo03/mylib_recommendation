from shared.database.base import MediaType
from shared.repositories.media import MediaRepository
from shared.schemas.media import MediaDetailResponse, MediaSearch


class SearchService:
    """Service to handle media search operations."""

    def __init__(self, media_repository: MediaRepository) -> None:
        """Initialize the service with a concrete media repository."""
        self._media_repository = media_repository

    async def search_medias(
        self,
        query: str,
        category: MediaType | None,
        page: int,
        page_size: int,
    ) -> MediaSearch:
        """Search medias using pagination and optional media type filter."""
        offset = (page - 1) * page_size
        return await self._media_repository.search_medias(
            query_str=query,
            category=category.value if category else None,
            limit=page_size,
            offset=offset,
        )

    async def get_media_detail(self, media_id: str) -> MediaDetailResponse:
        """Get media details for the provided media id."""
        return await self._media_repository.get_media_by_id(media_id=media_id)
