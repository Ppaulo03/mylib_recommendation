import time
from collections.abc import Callable
from uuid import uuid4

from fastapi import Request, Response
from fastapi.routing import APIRoute
from loguru import logger


class LoggingRoute(APIRoute):
    """Route class that adds per-request logging."""

    def get_route_handler(self) -> Callable:
        original_handler = super().get_route_handler()

        async def custom_handler(request: Request) -> Response:
            request_id = str(uuid4())
            request.state.request_id = request_id
            start_time = time.perf_counter()

            with logger.contextualize(
                request_id=request_id,
                method=request.method,
                path=request.url.path,
            ):
                response: Response = await original_handler(request)
                process_time = (time.perf_counter() - start_time) * 1000

                if response.status_code >= 400:
                    logger.warning("HTTP {} in {:.2f}ms", response.status_code, process_time)
                else:
                    logger.info("HTTP {} in {:.2f}ms", response.status_code, process_time)

                response.headers["X-Request-ID"] = request_id
                return response

        return custom_handler
