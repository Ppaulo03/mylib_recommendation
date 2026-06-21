"""Translation API client used by workers."""

from loguru import logger

from .base import APIBaseClient
from .config import get_api_settings

settings = get_api_settings()


class TranslateClient(APIBaseClient):
    """Client adapter for optional translation service."""

    def __init__(self) -> None:
        """Initialize translation endpoint settings and base client."""
        if hasattr(self, "_initialized"):
            return

        settings = get_api_settings()
        self.url_configured = bool(settings.TRANSLATE_URL)
        base_url = settings.TRANSLATE_URL or "http://offline"

        super().__init__(
            base_url=base_url,
            timeout=settings.TRANSLATE_TIMEOUT,
            max_concurrent=3,
        )

    async def translate(
        self,
        text: str,
        target_lang: str,
        source_lang: str = "auto",
        format: str = "text",
    ) -> str | None:
        """Translate text; return None if failed to allow retries."""
        if not self.url_configured or not text:
            return text

        payload = {
            "q": text,
            "target": target_lang,
            "source": source_lang,
            "format": format,
        }

        try:
            response = await self.post("translate", json=payload)
        except Exception as e:  # noqa: BLE001
            logger.error("Falha na tradução: {}", e)
            return None
        else:
            if isinstance(response, dict):
                return response.get("translatedText")
            return None

    async def translate_batch(
        self,
        texts: list[str],
        target_lang: str,
        source_lang: str = "auto",
        format: str = "text",
    ) -> list[str] | None:
        """Translate multiple texts; return None if batch fails."""
        if not self.url_configured or not texts:
            return texts

        payload = {
            "q": texts,
            "target": target_lang,
            "source": source_lang,
            "format": format,
        }
        try:
            response = await self.post("translate", json=payload)
        except Exception as e:  # noqa: BLE001
            logger.error("Falha na tradução batch: {}", e)
            return None

        translated = response.get("translatedText") if isinstance(response, dict) else None
        if isinstance(translated, list) and len(translated) == len(texts):
            return translated

        logger.warning("Resposta batch inesperada do tradutor.")
        return None
