from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from api.core.dependencies import get_db_session
from api.core.settings import get_settings
from api.features.recommendation.service import RecommendationService
from infrastructure.vector.qdrant_adapter import QdrantAdapter


def build_recommendation_service(session: AsyncSession) -> RecommendationService:
    settings = get_settings()
    vector_search = QdrantAdapter(
        qdrant_url=settings.vector.QDRANT_URL,
        qdrant_api_key=(
            settings.vector.QDRANT_API_KEY.get_secret_value()
            if settings.vector.QDRANT_API_KEY
            else None
        ),
        collection_name=settings.vector.VECTOR_COLLECTION_NAME,
        vector_name=settings.vector.VECTOR_NAME,
        prefer_grpc=settings.vector.QDRANT_PREFER_GRPC,
        timeout=settings.vector.QDRANT_TIMEOUT_SECONDS,
        qdrant_host=settings.vector.QDRANT_HOST,
        qdrant_port=settings.vector.QDRANT_PORT,
        qdrant_https=settings.vector.QDRANT_HTTPS,
    )
    return RecommendationService(
        session=session,
        vector_search=vector_search,
        rating_micro_boost=settings.vector.RATING_MICRO_BOOST,
        rating_scale_max=settings.vector.RATING_SCALE_MAX,
    )


def get_recommendation_service(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> RecommendationService:
    return build_recommendation_service(session)


RecommendationServiceDep = Annotated[RecommendationService, Depends(get_recommendation_service)]
