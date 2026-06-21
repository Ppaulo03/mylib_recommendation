from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from api.core.dependencies import get_db_session
from api.features.search.service import SearchService
from shared.repositories.media import MediaRepository


def build_search_service(session: AsyncSession) -> SearchService:
    """Create search service with configured repository adapter."""
    repository = MediaRepository(session=session)
    return SearchService(media_repository=repository)


def get_search_service(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> SearchService:
    """Provide request-scoped search service instance."""
    return build_search_service(session=session)


SearchServiceDep = Annotated[SearchService, Depends(get_search_service)]
