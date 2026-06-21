from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from shared.database.base import MediaType


class Media(BaseModel):
    """Representa uma mídia no resultado de busca da API."""

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    media_id: UUID = Field(..., validation_alias="id")
    title_primary: str
    media_type: MediaType = Field(..., validation_alias="category")
    image_url: str | None


class MediaDetail(Media):
    """Representa detalhes completos de uma mídia."""

    description_text: str
    release_year: int
    metadata: dict[str, Any]
    content_rating: str | None
    specific_genres: list[str] | None = Field(default_factory=list)
    global_genres: list[str] | None = Field(default_factory=list)


class MediaSearch(BaseModel):
    """Envelope de resposta para listagens de mídia com total."""

    items: list[Media]
    total: int


class MediaDetailResponse(BaseModel):
    """Envelope de resposta para detalhamento de mídia."""

    items: list[MediaDetail]
    total: int


class MediaCreate(BaseModel):
    """Schema para criação/upsert de mídias no banco de dados (Ingestão)."""

    title_primary: str
    category: MediaType
    slug: str
    is_translated: bool = False
    description_text: str | None = None
    release_year: int | None = None
    image_url: str | None = None
    rating_avg: float = 0.0
    num_ratings: int = 0
    content_rating: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    alternative_titles: list[str] = Field(default_factory=list)
    external_ids: list[str] = Field(default_factory=list)
