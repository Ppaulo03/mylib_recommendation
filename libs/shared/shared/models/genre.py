from typing import TYPE_CHECKING, Optional
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    Column,
    ForeignKey,
    Table,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import ENUM
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from shared.database.base import Base, MediaType

if TYPE_CHECKING:
    from .media import Media


genre_mappings = Table(
    "genre_mappings",
    Base.metadata,
    Column(
        "specific_genre_id",
        PG_UUID(as_uuid=True),
        ForeignKey("genres.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column(
        "global_genre_id",
        PG_UUID(as_uuid=True),
        ForeignKey("genres.id", ondelete="CASCADE"),
        primary_key=True,
    ),
)


media_genres = Table(
    "media_genres",
    Base.metadata,
    Column(
        "media_id",
        PG_UUID(as_uuid=True),
        ForeignKey("medias.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column(
        "genre_id",
        PG_UUID(as_uuid=True),
        ForeignKey("genres.id", ondelete="CASCADE"),
        primary_key=True,
    ),
)


class Genre(Base):
    """Modelo de gênero com mapeamento entre escopos específicos e globais."""

    __tablename__ = "genres"

    id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        server_default=text("extensions.uuid_generate_v4()"),
    )

    medias: Mapped[list["Media"]] = relationship(
        "Media", secondary=media_genres, back_populates="genres"
    )

    global_equivalents: Mapped[list["Genre"]] = relationship(
        "Genre",
        secondary=genre_mappings,
        primaryjoin=lambda: Genre.id == genre_mappings.c.specific_genre_id,
        secondaryjoin=lambda: Genre.id == genre_mappings.c.global_genre_id,
        back_populates="specific_sources",
    )

    specific_sources: Mapped[list["Genre"]] = relationship(
        "Genre",
        secondary=genre_mappings,
        primaryjoin=lambda: Genre.id == genre_mappings.c.global_genre_id,
        secondaryjoin=lambda: Genre.id == genre_mappings.c.specific_genre_id,
        back_populates="global_equivalents",
    )

    name_text: Mapped[str] = mapped_column(Text, nullable=False)
    slug: Mapped[str] = mapped_column(Text, unique=True, nullable=False)
    scope: Mapped[str] = mapped_column(Text, nullable=False)
    media_type: Mapped[MediaType] = mapped_column(
        ENUM(MediaType, name="media_type", create_type=False)
    )
    parent_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("genres.id", ondelete="SET NULL"),
        nullable=True,
    )

    # Relacionamentos
    parent: Mapped[Optional["Genre"]] = relationship("Genre", remote_side=[id], backref="subgenres")
    medias: Mapped[list["Media"]] = relationship(secondary="media_genres", back_populates="genres")

    __table_args__ = (
        UniqueConstraint("name_text", "scope", "media_type", name="unq_genre_name_scope"),
        CheckConstraint("scope IN ('specific', 'global')", name="check_genre_scope"),
    )
