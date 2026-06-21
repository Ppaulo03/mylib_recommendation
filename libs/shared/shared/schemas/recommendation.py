from uuid import UUID

from pydantic import BaseModel

from shared.database.base import MediaType


class RecommendationItem(BaseModel):
    media_id: UUID
    title_primary: str
    media_type: MediaType
    image_url: str | None = None
    score: float


class RecommendationResponse(BaseModel):
    items: list[RecommendationItem] | dict[str, list[RecommendationItem]]
    seed_media_id: UUID | None = None
