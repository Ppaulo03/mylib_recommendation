"""IGDB API client with token refresh logic."""

from typing import Any

import httpx
from loguru import logger

from .base import APIBaseClient
from .config import get_api_settings


class IGDBClient(APIBaseClient):
    """Client adapter for IGDB endpoints."""

    def __init__(self) -> None:
        """Initialize IGDB credentials and base client settings."""
        settings = get_api_settings()
        self._client_id = settings.IGDB_CLIENT_ID
        self._client_secret = settings.IGDB_CLIENT_SECRET.get_secret_value()

        super().__init__(base_url="https://api.igdb.com/v4", headers={"Client-ID": self._client_id})
        self._token: str | None = None

    async def _get_new_token(self) -> str:
        """Busca um novo token via OAuth2 Client Credentials."""
        logger.info("Solicitando novo Access Token para IGDB/Twitch...")
        url = "https://id.twitch.tv/oauth2/token"
        payload = {
            "client_id": self._client_id,
            "client_secret": self._client_secret,
            "grant_type": "client_credentials",
        }

        async with httpx.AsyncClient() as client:
            response = await client.post(url, data=payload)
            response.raise_for_status()
            data = response.json()
            return data["access_token"]

    async def _ensure_auth(self) -> None:
        """Garante que o header de Authorization esteja presente e atualizado."""
        if not self._token:
            self._token = await self._get_new_token()
            client = await self.get_http_client()
            client.headers.update({"Authorization": f"Bearer {self._token}"})
            logger.success("Autenticação IGDB atualizada com sucesso.")

    async def _request(self, method: str, endpoint: str, **kwargs: Any) -> Any:
        """Request para lidar com expiração de token (401)."""
        await self._ensure_auth()
        try:
            return await super()._request(method, endpoint, **kwargs)
        except httpx.HTTPStatusError as e:
            if e.response.status_code == 401:
                logger.warning("Token IGDB expirado. Tentando renovação...")
                self._token = None
                await self._ensure_auth()
                return await super()._request(method, endpoint, **kwargs)
            raise
