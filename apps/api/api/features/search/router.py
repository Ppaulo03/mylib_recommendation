from typing import Annotated

from fastapi import HTTPException, Query
from loguru import logger
from sqlalchemy.exc import SQLAlchemyError

from api.core.fastapi.routing import BaseRouter
from shared.schemas.media import MediaDetailResponse, MediaSearch

from .dependencies import SearchServiceDep
from .models import SearchRequest

router = BaseRouter(prefix="/search", tags=["Search"])


@router.get("", response_model=MediaSearch)
async def search(
    query_params: Annotated[SearchRequest, Query()],
    service: SearchServiceDep,
) -> MediaSearch:
    try:
        return await service.search_medias(
            query=query_params.q,
            category=query_params.category,
            page=query_params.page,
            page_size=query_params.page_size,
        )
    except (RuntimeError, SQLAlchemyError) as e:
        logger.exception("Search request failed")
        raise HTTPException(status_code=500, detail="Search failed") from e


@router.get("/{media_id}", response_model=MediaDetailResponse)
async def get_media_by_id(
    media_id: str,
    service: SearchServiceDep,
) -> MediaDetailResponse:
    try:
        return await service.get_media_detail(media_id=media_id)
    except (RuntimeError, SQLAlchemyError) as e:
        logger.exception("Get media by ID request failed")
        raise HTTPException(status_code=500, detail="Failed to retrieve media details") from e
