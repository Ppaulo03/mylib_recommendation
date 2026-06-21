from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr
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


class DatabaseSettings(SharedConfig):
    """Configurações de conexão com o banco de dados PostgreSQL."""

    USER: str = Field(default=..., alias="POSTGRES_USER")
    PASSWORD: SecretStr = Field(default=..., alias="POSTGRES_PASSWORD")
    HOST: str = Field(default=..., alias="POSTGRES_HOST")
    PORT: int = Field(default=5432, alias="POSTGRES_PORT")
    NAME: str = Field(default=..., alias="POSTGRES_DB")

    @property
    def url(self) -> SecretStr:
        """Retorna a URL de conexão formatada para o SQLAlchemy."""
        return SecretStr(
            f"postgresql://{self.USER}:{self.PASSWORD.get_secret_value()}@{self.HOST}:{self.PORT}/{self.NAME}"
        )


class Settings(SharedConfig):
    """Configurações globais compartilhadas entre API e Workers."""

    ENV: Literal["dev", "prod", "test"] = Field(default="dev", alias="ENV")
    db: DatabaseSettings = DatabaseSettings()


@lru_cache
def get_settings() -> Settings:
    """Retorna uma instância singleton das configurações compartilhadas."""
    return Settings()
