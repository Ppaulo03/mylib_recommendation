from typing import Annotated
from uuid import UUID

from fastapi import HTTPException, Query
from loguru import logger
from sqlalchemy.exc import SQLAlchemyError

from api.core.exceptions import (
    RecommendationProviderError,
    RecommendationSeedNotFoundError,
)
from api.core.fastapi.routing import BaseRouter
from shared.database.base import MediaType

from .dependencies import RecommendationServiceDep
from .models import RecommendationResponse

router = BaseRouter(prefix="/recommendation", tags=["Recommendation"])


@router.get("", response_model=RecommendationResponse)
async def recommend(
    seed_ids: Annotated[list[UUID], Query(description="IDs das mídias semente")],
    service: RecommendationServiceDep,
    category: MediaType | None = None,
    limit: int = Query(default=20, ge=1, le=100),
) -> RecommendationResponse:
    """Generate recommendations from one or more seed media items."""
    try:
        return await service.recommend_for_seeds(
            seed_ids=seed_ids,
            category=category,
            limit=limit,
        )
    except RecommendationSeedNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e)) from e
    except RecommendationProviderError as e:
        raise HTTPException(status_code=502, detail=str(e)) from e
    except (RuntimeError, SQLAlchemyError) as e:
        logger.exception("Recommendation request failed")
        raise HTTPException(status_code=500, detail="Failed to generate recommendations") from e
