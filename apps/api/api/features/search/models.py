from pydantic import BaseModel, Field, field_validator

from shared.database.base import MediaType


class SearchRequest(BaseModel):
    """Parâmetros de consulta para busca paginada de mídias."""

    q: str = Field(..., min_length=1, max_length=100, description="Texto para busca")
    category: MediaType | None = Field(default=None, description="Tipo de mídia")
    page: int = Field(default=1, ge=1, le=1000, description="Número da página")
    page_size: int = Field(default=20, ge=1, le=100, description="Número de itens por página")

    @field_validator("q")
    @classmethod
    def validate_query_text(cls, value: str) -> str:
        """Bloqueia caracteres de controle e padrões de injection óbvios sem restringir acentos."""
        cleaned = value.strip()
        if not cleaned:
            msg = "Texto de busca não pode ser vazio"
            raise ValueError(msg)

        forbidden_tokens = ("--", "/*", "*/", ";", "\x00")
        if any(token in cleaned for token in forbidden_tokens):
            msg = "Texto de busca contém caracteres inválidos"
            raise ValueError(msg)

        return cleaned
