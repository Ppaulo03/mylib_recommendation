"""Schemas for background translation communication."""

from pydantic import BaseModel


class TranslationMessage(BaseModel):
    """Payload for translation queue messages."""

    trigger: str = "pending_descriptions"
