from typing import Any

from infrastructure.queue.factory import get_message_broker
from infrastructure.queue.rabbitmq_adapter import RabbitMQAdapter


def create_broker() -> Any:
    """Create and return a native RabbitBroker instance for the workers."""
    adapter = get_message_broker()
    if not isinstance(adapter, RabbitMQAdapter):
        msg = "Workers require RabbitMQ adapter"
        raise TypeError(msg)
    return adapter.get_native_broker()
