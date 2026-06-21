import enum

from sqlalchemy.ext.asyncio import AsyncAttrs
from sqlalchemy.orm import DeclarativeBase


class Base(AsyncAttrs, DeclarativeBase):
    """Base declarativa assíncrona compartilhada pelos modelos SQLAlchemy."""

    pass


class MediaType(enum.Enum):
    """Tipos de mídia suportados no domínio da aplicação."""

    movie = "movie"
    series = "series"
    game = "game"
    anime = "anime"
    manga = "manga"


class InteractionStatus(enum.Enum):
    """Estados possíveis de interação do usuário com uma mídia."""

    planned = "planned"
    in_progress = "in_progress"
    completed = "completed"
    abandoned = "abandoned"
    on_hold = "on_hold"
