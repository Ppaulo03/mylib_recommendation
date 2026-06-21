"""MAL client backed by Jikan API."""

from .base import APIBaseClient


class MALClient(APIBaseClient):
    """Rate-limited client for MyAnimeList public data via Jikan."""

    def __init__(self) -> None:
        """Initialize MAL client defaults and rate-limit behavior."""
        super().__init__(
            base_url="https://api.jikan.moe/v4/",
            max_concurrent=1,
            max_connections=1,
            timeout=20,
        )
        self._last_request_time = 0
        self._rate_limit_delay = 0.8
