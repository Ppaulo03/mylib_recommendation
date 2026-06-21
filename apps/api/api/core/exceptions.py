from fastapi import status


class BaseError(Exception):
    """Base HTTP-aware exception."""

    def __init__(self, detail: str, status_code: int = status.HTTP_400_BAD_REQUEST) -> None:
        """Store detail message and HTTP status code."""
        super().__init__(detail)
        self.detail = detail
        self.status_code = status_code


class NotFoundError(BaseError):
    """404 resource not found."""

    def __init__(self, detail: str = "Recurso não encontrado") -> None:
        """Default to 404."""
        super().__init__(detail, status.HTTP_404_NOT_FOUND)


class ExternalProviderError(BaseError):
    """502 upstream service failure."""

    def __init__(self, detail: str = "Falha na comunicação com serviço externo") -> None:
        """Default to 502."""
        super().__init__(detail, status.HTTP_502_BAD_GATEWAY)


class RecommendationSeedNotFoundError(NotFoundError):
    """Seed media not found in the vector store."""


RecommendationProviderError = ExternalProviderError
