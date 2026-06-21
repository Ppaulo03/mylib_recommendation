import asyncio
from datetime import datetime

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from loguru import logger
from pydantic import BaseModel, Field
from pytz import timezone

from infrastructure.queue.config import QUEUE_INGEST_FULL
from infrastructure.queue.factory import get_message_broker


class TriggerMessage(BaseModel):
    """Mensagem simples para disparar tarefas via worker."""

    triggered_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone("America/Sao_Paulo"))
    )
    reason: str = "Scheduled task"
    only_active: bool = False


async def trigger_task(queue_name: str, task_name: str, only_active: bool = False) -> None:
    """Publica uma mensagem na fila para disparar uma tarefa."""
    logger.info(
        f"Disparando tarefa agendada: {task_name} na fila {queue_name} (Active Only: {only_active})"
    )

    broker = get_message_broker()
    try:
        await broker.connect()
        await broker.publish(
            TriggerMessage(reason=f"Scheduled {task_name}", only_active=only_active),
            queue_name=queue_name,
        )
        logger.success(f"Tarefa {task_name} enviada com sucesso.")
    except Exception as e:  # noqa: BLE001
        logger.error(f"Erro ao disparar tarefa {task_name}: {e}")
    finally:
        await broker.close()


async def run_scheduler() -> None:
    """Entrypoint do serviço de agendamento."""
    logger.info("Iniciando Scheduler Service (TZ: America/Sao_Paulo)...")

    tz = timezone("America/Sao_Paulo")
    scheduler = AsyncIOScheduler(timezone=tz)

    # Ingestão: Todo domingo às 03:00 (Apenas janela ativa)
    scheduler.add_job(
        trigger_task,
        CronTrigger(day_of_week="mon", hour=1, minute=0, timezone=tz),
        args=[QUEUE_INGEST_FULL, "Active Ingest", True],
        name="ingest_monday_1am",
    )

    scheduler.start()

    for job in scheduler.get_jobs():
        logger.info(f"Job '{job.name}' agendado para: {job.next_run_time}")

    logger.success("Scheduler iniciado com sucesso.")

    try:
        while True:
            await asyncio.sleep(3600)
    except (KeyboardInterrupt, SystemExit):
        logger.info("Scheduler finalizado.")
        scheduler.shutdown()


async def main() -> None:
    """Start the scheduler worker process."""
    await run_scheduler()


if __name__ == "__main__":
    asyncio.run(main())
