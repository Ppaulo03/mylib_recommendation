from datetime import datetime
from typing import TYPE_CHECKING, Any
from uuid import UUID

import sqlalchemy as sa
from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, ENUM, JSONB, TSVECTOR
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.ext.mutable import MutableList
from sqlalchemy.orm import Mapped, mapped_column, relationship

from shared.database.base import Base, MediaType

if TYPE_CHECKING:
    from .genre import Genre


class Media(Base):
    """Modelo persistente de mídia com metadados e campos de busca."""

    __tablename__ = "medias"
    __table_args__ = (
        UniqueConstraint("category", "title_primary", "release_year", name="unq_media_identity"),
        CheckConstraint("rating_avg >= 0 AND rating_avg <= 5", name="check_rating_range"),
        Index("idx_medias_search_gin", "search_vector", postgresql_using="gin"),
        Index(
            "idx_medias_trgm_simple",
            "search_text_simple",
            postgresql_using="gin",
            postgresql_ops={"search_text_simple": "gin_trgm_ops"},
        ),
        Index("idx_medias_category_rating", "category", text("rating_avg DESC NULLS LAST")),
    )

    id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        server_default=text("extensions.uuid_generate_v4()"),
    )
    category: Mapped[MediaType] = mapped_column(
        ENUM(MediaType, name="media_type", create_type=False)
    )
    is_translated: Mapped[bool] = mapped_column(
        sa.Boolean, server_default=text("true"), nullable=False
    )
    slug: Mapped[str] = mapped_column(Text, nullable=False)
    title_primary: Mapped[str] = mapped_column(Text, nullable=False)
    description_text: Mapped[str | None] = mapped_column(Text)
    release_year: Mapped[int | None]
    image_url: Mapped[str | None] = mapped_column(Text)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        server_default=text("'{}'"),
        name="metadata",
    )
    rating_avg: Mapped[float | None] = mapped_column(Numeric(3, 2), server_default=text("0"))
    rating_adjusted: Mapped[float | None] = mapped_column(
        Numeric(3, 2), server_default=text("0"), nullable=False
    )
    num_ratings: Mapped[int] = mapped_column(Integer, server_default=text("0"), nullable=False)
    popularity: Mapped[int] = mapped_column(Integer, server_default=text("0"), nullable=False)
    alternative_titles: Mapped[list[str] | None] = mapped_column(
        ARRAY(Text), server_default=text("'{}'::text[]")
    )
    content_rating: Mapped[str | None] = mapped_column(String(10))
    external_ids: Mapped[list[str]] = mapped_column(
        MutableList.as_mutable(ARRAY(Text)),
        server_default=text("'{}'::text[]"),
        nullable=False,
        default=list,
    )

    # Campos de Busca (FTS)
    search_vector: Mapped[Any | None] = mapped_column(TSVECTOR)
    search_text_simple: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), server_default=sa.func.now()
    )
    updated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), server_default=sa.func.now()
    )
    vector_indexed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Timestamp when indexed in Qdrant",
    )

    # Relacionamentos
    genres: Mapped[list["Genre"]] = relationship(secondary="media_genres", back_populates="medias")
