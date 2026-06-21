import asyncio
from typing import Any
from urllib.parse import parse_qs, urlencode, urlparse, urlunparse

from faststream.rabbit import RabbitBroker
from loguru import logger
from pydantic import BaseModel

from shared.ports.message_broker import IMessageBroker

_HEARTBEAT_SECONDS = 30


def _inject_heartbeat(url: str, heartbeat: int) -> str:
    """Return the AMQP URL with heartbeat query param set."""
    parsed = urlparse(url)
    params = parse_qs(parsed.query)
    params["heartbeat"] = [str(heartbeat)]
    new_query = urlencode({k: v[0] for k, v in params.items()})
    return urlunparse(parsed._replace(query=new_query))


class RabbitMQAdapter(IMessageBroker):
    """Adapter do RabbitMQ baseado em FastStream."""

    def __init__(self, url: str) -> None:
        """Inicializa o broker RabbitMQ com URL de conexão."""
        self._url = url
        self._broker = RabbitBroker(_inject_heartbeat(url, _HEARTBEAT_SECONDS))
        self.logger = logger.bind(request_id="RABBITMQ")
        self._connected = False
        self._lock = asyncio.Lock()

    @property
    def is_connected(self) -> bool:
        """Verifica se o broker está considerado conectado pelo adapter."""
        return self._connected

    async def connect(self) -> None:
        """Estabelece conexão com o broker RabbitMQ com proteção contra concorrência."""
        if self._connected:
            return

        async with self._lock:
            if self._connected:
                return
            try:
                await self._broker.connect()
                self._connected = True
                self.logger.info("RabbitMQ Connected.")
            except Exception:
                self._connected = False
                raise

    async def close(self) -> None:
        """Fecha a conexão ativa com o broker RabbitMQ."""
        self.logger.info("Closing RabbitMQ connection...")
        await self._broker.stop()
        self._connected = False

    async def publish(
        self,
        message: BaseModel,
        queue_name: str,
        exchange_name: str | None = None,
        **kwargs: Any,
    ) -> None:
        """Publica uma mensagem no RabbitMQ com suporte a conexão preguiçosa."""
        if not self._connected:
            try:
                await self.connect()
            except Exception as e:
                msg = f"Cannot publish message: RabbitMQ connection failed: {e}"
                self.logger.exception(msg)
                raise RuntimeError(msg) from e

        await self._broker.publish(message, queue=queue_name, exchange=exchange_name, **kwargs)

    def get_native_broker(self) -> RabbitBroker:
        """Retorna a instância nativa do broker para integrações avançadas."""
        return self._broker
