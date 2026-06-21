"""Queue configuration loaded from typed infrastructure settings."""

from infrastructure.settings import get_infrastructure_settings

settings = get_infrastructure_settings()

QUEUE_INGEST_FULL = settings.queue.QUEUE_INGEST_FULL
QUEUE_TRANSLATE = settings.queue.QUEUE_TRANSLATE
