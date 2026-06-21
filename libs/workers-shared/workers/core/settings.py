from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

from shared.utils.dotenv import find_dotenv

DOTENV = find_dotenv()


class SharedConfig(BaseSettings):
    """Classe base para compartilhar a localização do .env."""

    model_config = SettingsConfigDict(
        env_file=DOTENV,
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )


class MessagingSettings(SharedConfig):
    """Configurações de smoke checks do worker."""

    WORKER_SMOKE_CHECKS_ENABLED: bool = Field(default=True, alias="WORKER_SMOKE_CHECKS_ENABLED")


class Settings(SharedConfig):
    """Agrupa as configurações do ambiente dos workers."""

    ENV: Literal["dev", "prod", "test"] = Field(default="dev", alias="ENV")
    messaging: MessagingSettings = MessagingSettings()


@lru_cache
def get_settings() -> Settings:
    """Retorna as configurações carregadas e cacheadas do ambiente."""
    return Settings()
