"""Configurações tipadas para a camada de infraestrutura (queue, cache)."""

from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

from shared.utils.dotenv import find_dotenv

DOTENV = find_dotenv()


class SharedConfig(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=DOTENV,
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )


class BrokerSettings(SharedConfig):
    RABBITMQ_URL: str = Field(default="amqp://guest:guest@localhost:5672/", alias="RABBITMQ_URL")
    BROKER_TYPE: Literal["rabbitmq"] = Field(default="rabbitmq", alias="BROKER_TYPE")


class QueueSettings(SharedConfig):
    QUEUE_INGEST_FULL: str = Field(default="ingest_full_queue", alias="QUEUE_INGEST_FULL")
    QUEUE_TRANSLATE: str = Field(default="translate_descriptions_queue", alias="QUEUE_TRANSLATE")


class RedisSettings(SharedConfig):
    REDIS_URL: str = Field(default="redis://localhost:6379/0", alias="REDIS_URL")


class InfrastructureSettings(SharedConfig):
    broker: BrokerSettings = BrokerSettings()
    queue: QueueSettings = QueueSettings()
    cache: RedisSettings = RedisSettings()


@lru_cache
def get_infrastructure_settings() -> InfrastructureSettings:
    """Retorna a instância única de configurações de infraestrutura."""
    return InfrastructureSettings()
