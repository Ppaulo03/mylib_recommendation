from datetime import datetime
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    Text,
    text,
)
from sqlalchemy.dialects.postgresql import ENUM
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from shared.database.base import Base, InteractionStatus, MediaType

if TYPE_CHECKING:
    from .media import Media


class UserInteraction(Base):
    """Modelo de interação entre usuário e mídia na biblioteca."""

    __tablename__ = "user_interactions"

    user_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, nullable=False)
    media_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("medias.id", ondelete="CASCADE"),
        primary_key=True,
    )

    media_type: Mapped[MediaType] = mapped_column(
        ENUM(MediaType, name="media_type", create_type=False), nullable=False
    )
    status: Mapped[InteractionStatus] = mapped_column(
        ENUM(InteractionStatus, name="interaction_status", create_type=False),
        server_default=text("'planned'"),
        nullable=False,
    )

    current_progress: Mapped[int] = mapped_column(Integer, server_default=text("0"), nullable=False)
    rating: Mapped[float | None] = mapped_column(Numeric(3, 2), nullable=True)
    is_favorite: Mapped[bool] = mapped_column(Boolean, server_default=text("false"), default=False)
    review: Mapped[str | None] = mapped_column(Text, nullable=True)

    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=text("now()"),
        onupdate=text("now()"),
        nullable=False,
    )
    media: Mapped["Media"] = relationship("Media")

    __table_args__ = (
        CheckConstraint("rating >= 0 AND rating <= 5", name="check_interaction_rating_range"),
        Index(
            "unq_user_favorite_per_type",
            "user_id",
            "media_type",
            unique=True,
            postgresql_where=text("is_favorite IS TRUE"),
        ),
    )
