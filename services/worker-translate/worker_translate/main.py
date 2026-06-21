"""Entrypoint for the dedicated translation background worker."""

import asyncio

from faststream import FastStream
from faststream.rabbit import RabbitBroker
from loguru import logger

from infrastructure.observability.logger import setup_global_logger
from infrastructure.settings import get_infrastructure_settings

from .router import router

settings = get_infrastructure_settings()
broker = RabbitBroker(settings.broker.RABBITMQ_URL)
broker.include_router(router)

app = FastStream(broker)


async def main() -> None:
    """Run the translation worker standalone."""
    setup_global_logger(service_name="translate_worker")
    logger.info("Iniciando Worker de Tradução Dedicado...")
    await app.run()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.warning("Interrompido pelo usuário.")
