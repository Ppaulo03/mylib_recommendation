from functools import lru_cache

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

from shared.utils.dotenv import find_dotenv

DOTENV = find_dotenv()


class ExternalAPISettings(BaseSettings):
    """Configurações de APIs externas usadas pelos workers e API."""

    model_config = SettingsConfigDict(
        env_file=DOTENV,
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    MAL_CLIENT_ID: str = Field(default=..., alias="MAL_CLIENT_ID")
    MAL_CLIENT_SECRET: SecretStr = Field(default=..., alias="MAL_CLIENT_SECRET", repr=False)
    TMDB_API_KEY: SecretStr = Field(default=..., alias="TMDB_API_KEY", repr=False)
    STEAMGRIDDB_API_KEY: SecretStr = Field(default=..., alias="STEAMGRIDDB_API_KEY", repr=False)
    IGDB_CLIENT_ID: str = Field(default=..., alias="IGDB_CLIENT_ID")
    IGDB_CLIENT_SECRET: SecretStr = Field(default=..., alias="IGDB_CLIENT_SECRET", repr=False)
    TRANSLATE_URL: str | None = Field(default=None, alias="TRANSLATE_URL")
    TRANSLATE_API_KEY: SecretStr | None = Field(default=None, alias="TRANSLATE_API_KEY", repr=False)
    TRANSLATE_TIMEOUT: int = Field(default=180, alias="TRANSLATE_TIMEOUT")


@lru_cache
def get_api_settings() -> ExternalAPISettings:
    """Retorna as configurações carregadas e cacheadas para API clients."""
    return ExternalAPISettings()
