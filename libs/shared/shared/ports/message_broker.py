from abc import ABC, abstractmethod
from typing import Any, TypeVar

from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)


class IMessageBroker(ABC):
    """Interface agnóstica para brokers de mensageria."""

    @abstractmethod
    async def connect(self) -> None:
        """Estabelece conexão com o provedor."""
        pass

    @abstractmethod
    async def close(self) -> None:
        """Encerra a conexão graciosamente."""
        pass

    @abstractmethod
    async def publish(
        self,
        message: BaseModel,
        queue_name: str,
        exchange_name: str | None = None,
        **kwargs: Any,
    ) -> None:
        """
        Publica uma mensagem Pydantic em uma fila/tópico.

        Args:
            message: O payload validado (Pydantic Model).
            queue_name: Nome da fila ou tópico destino.
            exchange_name: Opcional, usado em AMQP (RabbitMQ).
            **kwargs: Argumentos extras repassados ao broker subjacente.

        """
        pass
