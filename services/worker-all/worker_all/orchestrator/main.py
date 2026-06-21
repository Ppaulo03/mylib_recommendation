import asyncio

from faststream import FastStream
from loguru import logger
from worker_ingest.main import cleanup
from worker_ingest.router import router as ingest_router
from worker_translate.router import router as translate_router

from infrastructure.observability.logger import setup_global_logger
from workers.core.broker import create_broker

setup_global_logger(service_name="WORKER-ORCHESTRATOR")
broker = create_broker()

broker.include_router(ingest_router)
broker.include_router(translate_router)

app = FastStream(broker, on_shutdown=[cleanup])


async def run() -> None:
    """Run the orchestrated worker application."""
    logger.info("Starting Orchestrated Workers...")
    await app.run()


if __name__ == "__main__":
    asyncio.run(run())
