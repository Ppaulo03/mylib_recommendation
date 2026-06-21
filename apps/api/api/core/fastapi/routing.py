from typing import Any

from fastapi import APIRouter

from .logging_route import LoggingRoute


class BaseRouter(APIRouter):
    """APIRouter with LoggingRoute as the default route class."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        if "route_class" not in kwargs:
            kwargs["route_class"] = LoggingRoute
        super().__init__(*args, **kwargs)
