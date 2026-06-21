"""RabbitMQ router for the dedicated translation worker."""

from faststream.middlewares import AckPolicy
from faststream.rabbit import RabbitRouter
from loguru import logger

from infrastructure.queue.config import QUEUE_TRANSLATE
from shared.schemas.translation import TranslationMessage

from .jobs.translate import run_translation_job

router = RabbitRouter()


@router.subscriber(QUEUE_TRANSLATE, ack_policy=AckPolicy.ACK_FIRST)
async def handle_translation_trigger(msg: TranslationMessage) -> None:
    """Handle triggers to translate all pending descriptions."""
    logger.info("Gatilho de tradução recebido via RabbitMQ.")
    try:
        await run_translation_job()
    except Exception as e:
        logger.error("Falha ao processar gatilho de tradução: {}", e)
        raise
