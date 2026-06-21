from fastapi import APIRouter


def get_routers() -> list[APIRouter]:
    from .recommendation.router import router as recommendation_router
    from .search.router import router as search_router

    return [search_router, recommendation_router]
