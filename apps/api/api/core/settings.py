from functools import lru_cache
from typing import Literal

from pydantic import AliasChoices, Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

from shared.utils.dotenv import find_dotenv


class SharedConfig(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=find_dotenv(),
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )


class VectorSettings(SharedConfig):
    QDRANT_URL: str = Field(default="http://localhost:6333", alias="QDRANT_URL")
    QDRANT_API_KEY: SecretStr | None = Field(default=None, alias="QDRANT_API_KEY", repr=False)
    QDRANT_HOST: str | None = Field(default=None, alias="QDRANT_HOST")
    QDRANT_PORT: int | None = Field(default=None, alias="QDRANT_PORT")
    QDRANT_HTTPS: bool | None = Field(default=None, alias="QDRANT_HTTPS")
    VECTOR_COLLECTION_NAME: str = Field(
        default="medias_multimodal",
        validation_alias=AliasChoices("QDRANT_COLLECTION_NAME", "VECTOR_COLLECTION_NAME"),
    )
    VECTOR_NAME: str = Field(default="multimodal", alias="VECTOR_NAME")
    RATING_MICRO_BOOST: float = Field(default=0.5, alias="RATING_MICRO_BOOST")
    RATING_SCALE_MAX: float = Field(default=5.0, alias="RATING_SCALE_MAX")
    QDRANT_PREFER_GRPC: bool = Field(default=False, alias="QDRANT_PREFER_GRPC")
    QDRANT_TIMEOUT_SECONDS: int = Field(default=30, alias="QDRANT_TIMEOUT_SECONDS")


class Settings(SharedConfig):
    ENV: Literal["dev", "prod", "test"] = Field(default="dev", alias="ENV")
    vector: VectorSettings = VectorSettings()


@lru_cache
def get_settings() -> Settings:
    return Settings()
