from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from infrastructure.observability.logger import setup_global_logger

from .core.fastapi.handlers import setup_exception_handlers
from .core.settings import get_settings


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    setup_global_logger(service_name="API")
    yield


def load_routers(app: FastAPI) -> None:
    from .features import get_routers

    for router in get_routers():
        app.include_router(router)


def create_app() -> FastAPI:
    settings = get_settings()
    in_production = settings.ENV == "prod"

    app = FastAPI(
        docs_url=None if in_production else "/docs",
        redoc_url=None if in_production else "/redoc",
        openapi_url=None if in_production else "/openapi.json",
        lifespan=lifespan,
    )
    setup_exception_handlers(app)
    load_routers(app)
    return app


app = create_app()

if __name__ == "__main__":
    import uvicorn

    uvicorn.run("api.app:app", host="127.0.0.1", port=8000, reload=True)
