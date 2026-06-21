"""Shared HTTP client abstractions used by worker API integrations."""

import asyncio
import time
from typing import Any, ClassVar, TypeVar

import httpx
from loguru import logger
from tenacity import (
    retry,
    retry_if_exception,
    stop_after_attempt,
    wait_exponential,
)


def is_retryable_exception(exception: BaseException) -> bool:
    """Return whether an exception should trigger retry logic."""
    if isinstance(exception, httpx.HTTPStatusError):
        return exception.response.status_code in {429, 499, 502, 503, 504}
    return isinstance(exception, (httpx.ConnectError, httpx.TimeoutException, httpx.NetworkError))


T = TypeVar("T", bound="APIBaseClient")


class SingletonMeta(type):
    """Simple singleton metaclass used by API clients."""

    _instances: ClassVar[dict[type, object]] = {}
    _lock = asyncio.Lock()

    def __call__(cls, *args: Any, **kwargs: Any) -> Any:
        """Return a cached instance for each concrete class."""
        if cls not in cls._instances:
            instance = super().__call__(*args, **kwargs)
            cls._instances[cls] = instance
        return cls._instances[cls]


class APIBaseClient(metaclass=SingletonMeta):
    """Base asynchronous HTTP client with retry and throttling controls."""

    _instances: ClassVar[dict[type["APIBaseClient"], "APIBaseClient"]] = {}
    _lock = asyncio.Lock()
    _last_request_time = 0
    _rate_limit_delay = 0.01

    def __init__(
        self,
        base_url: str,
        max_concurrent: int = 10,
        max_connections: int | None = None,
        timeout: int = 15,
        params: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        """Initialize reusable HTTP client settings for an integration."""
        if hasattr(self, "_initialized"):
            return
        self._initialized = True
        self.base_url = base_url.rstrip("/")
        self.params = params or {}
        self.headers = headers or {}
        self.timeout = timeout

        self.limits = httpx.Limits(
            max_connections=max_connections or max_concurrent + 5,
            max_keepalive_connections=max_concurrent,
            keepalive_expiry=30.0,
        )

        self._semaphore = asyncio.Semaphore(max_concurrent)
        self.http_client: httpx.AsyncClient | None = None

    async def close(self) -> None:
        """Close the underlying HTTP client if it is open."""
        if self.http_client and not self.http_client.is_closed:
            await self.http_client.aclose()

    async def get_http_client(self) -> httpx.AsyncClient:
        """Lazily build and return the shared AsyncClient instance."""
        if self.http_client is None or self.http_client.is_closed:
            async with self._lock:
                if self.http_client is None or self.http_client.is_closed:
                    logger.debug(
                        "Inicializando novo AsyncClient para {}",
                        self.__class__.__name__,
                    )
                    self.http_client = httpx.AsyncClient(
                        headers=self.headers,
                        timeout=self.timeout,
                        limits=self.limits,
                        http2=True,
                    )
        return self.http_client

    @retry(
        retry=retry_if_exception(is_retryable_exception),
        wait=wait_exponential(multiplier=2, min=5, max=10),
        stop=stop_after_attempt(3),
        before_sleep=lambda retry_state: logger.warning(
            "Tentativa {}/{} falhou | {} | Erro: {} | Retrying em {:.1f}s...",
            retry_state.attempt_number,
            getattr(retry_state.retry_object.stop, "max_attempt_number", "?"),
            (retry_state.args[2] if retry_state.args and len(retry_state.args) > 2 else "?"),
            (repr(retry_state.outcome.exception()) if retry_state.outcome else "Desconhecido"),
            retry_state.next_action.sleep if retry_state.next_action else 0,
        ),
        reraise=True,
    )
    async def _execute_with_retry(self, method: str, url: str, **kwargs: Any) -> dict[str, Any]:
        """Execute a request with retry strategy and JSON decoding fallback."""
        if "json" in kwargs and kwargs["json"] is None:
            kwargs.pop("json")

        client = await self.get_http_client()
        response = await client.request(method, url, **kwargs)
        response.raise_for_status()
        try:
            return response.json()
        except (httpx.DecodingError, ValueError):
            return {"status": "success", "raw_body": response.text}

    async def _request(self, method: str, endpoint: str, **kwargs: Any) -> dict[str, Any]:
        """Build URL and execute a bounded request through the retry pipeline."""
        endpoint = endpoint.lstrip("/")
        url = f"{self.base_url}/{endpoint}"
        async with self._semaphore:
            return await self._execute_with_retry(method, url, **kwargs)

    async def get(self, endpoint: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        """Execute a GET request honoring client rate-limit delay."""
        elapsed = time.monotonic() - self._last_request_time
        delay = max(0, self._rate_limit_delay - elapsed)
        if delay > 0:
            await asyncio.sleep(delay)
        final_params = self.params | (params or {})
        response = await self._request("GET", endpoint, params=final_params)
        self._last_request_time = time.monotonic()
        return response

    async def post(
        self,
        endpoint: str,
        params: dict[str, Any] | None = None,
        json: dict[str, Any] | None = None,
        data: dict[str, Any] | str | None = None,
    ) -> dict[str, Any]:
        """Execute a POST request with merged default query params and rate-limit delay."""
        elapsed = time.monotonic() - self._last_request_time
        delay = max(0, self._rate_limit_delay - elapsed)
        if delay > 0:
            await asyncio.sleep(delay)

        final_params = self.params | (params or {})
        response = await self._request("POST", endpoint, params=final_params, json=json, data=data)
        self._last_request_time = time.monotonic()
        return response
