from functools import lru_cache

from infrastructure.settings import get_infrastructure_settings
from shared.ports.message_broker import IMessageBroker

from .rabbitmq_adapter import RabbitMQAdapter


@lru_cache(maxsize=1)
def get_message_broker() -> IMessageBroker:
    """Retorna a implementação do broker configurada no ambiente."""
    settings = get_infrastructure_settings()
    broker_type = settings.broker.BROKER_TYPE
    broker_url = settings.broker.RABBITMQ_URL

    if broker_type == "rabbitmq":
        return RabbitMQAdapter(broker_url)

    msg = f"Unsupported broker type: {broker_type}"
    raise ValueError(msg)
