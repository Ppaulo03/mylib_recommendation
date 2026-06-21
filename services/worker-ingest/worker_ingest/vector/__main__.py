"""Standalone entry point: python -m worker_ingest.vector."""

import asyncio

from loguru import logger

from infrastructure.observability.logger import setup_global_logger

from ..errors import IngestTechnicalError
from .ingestor import VectorIngestor


async def main() -> None:
    """Run the vector ingestor as a standalone process."""
    setup_global_logger(service_name="vector_ingest")
    ingestor = VectorIngestor()
    try:
        await ingestor.run()
    except IngestTechnicalError as e:
        logger.critical(f"Falha técnica no ingestor: {e}")
        raise
    except Exception as e:
        logger.exception(f"Falha técnica inesperada no ingestor: {e}")
        raise


asyncio.run(main())
