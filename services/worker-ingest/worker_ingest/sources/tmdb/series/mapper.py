"""Mapper for TMDB TV series data to MediaCreate schema."""

from typing import Any

from shared.database.base import MediaType
from shared.schemas.media import MediaCreate

from .._shared import TMDB_IMAGE_BASE, _build_slug, _normalize_rating


def _extract_tv_content_rating(data: dict[str, Any]) -> str:
    results = data.get("content_ratings", {}).get("results", [])
    if not results:
        return "N/A"

    priority = {"BR": 1, "US": 2, "PT": 3, "GB": 4}
    best_rating = None
    best_priority = 99

    for r in results:
        country = r.get("iso_3166_1")
        if country in priority and priority[country] < best_priority:
            normalized = _normalize_rating(r.get("rating"), country)
            if normalized != "N/A":
                best_rating = normalized
                best_priority = priority[country]
                if best_priority == 1:
                    break
    return best_rating or "N/A"


def _is_anime(data: dict[str, Any]) -> bool:
    keywords = data.get("keywords", {}).get("results", [])
    if any(k.get("id") == 210024 for k in keywords):
        return True
    genres = {g.get("id") for g in data.get("genres", [])}
    if 16 in genres:
        origins = set(data.get("origin_country", []))
        if origins & {"JP", "CN", "KR"}:
            return True
    return False


async def map_series_to_media(data: dict[str, Any]) -> MediaCreate | None:
    """Map TMDB series data to MediaCreate schema, or None if series is anime."""
    if _is_anime(data):
        return None

    raw_date = data.get("first_air_date", "")
    year = int(raw_date.split("-")[0]) if raw_date else 0
    title = data.get("name", "")
    tmdb_id = data.get("id", 0)
    poster = data.get("poster_path")

    alternative_titles = list(
        (
            {
                t.get("data", {}).get("title")
                for t in data.get("translations", {}).get("translations", [])
                if t.get("data", {}).get("title")
            }
            | {data.get("original_name")}
        )
        - {title}
    )
    alternative_titles = [v for v in alternative_titles if isinstance(v, str)]

    return MediaCreate(
        category=MediaType.series,
        title_primary=title,
        slug=_build_slug(title, year, tmdb_id),
        is_translated=True,
        description_text=data.get("overview", ""),
        release_year=year,
        image_url=f"{TMDB_IMAGE_BASE}{poster}" if poster else None,
        rating_avg=round(data.get("vote_average", 0) / 2, 2),
        num_ratings=int(data.get("vote_count", 0) or 0),
        content_rating=_extract_tv_content_rating(data),
        alternative_titles=alternative_titles,
        metadata={
            "tmdb_id": tmdb_id,
            "original_name": data.get("original_name"),
            "number_of_episodes": data.get("number_of_episodes"),
            "number_of_seasons": data.get("number_of_seasons"),
            "status": data.get("status"),
        },
        external_ids=[str(tmdb_id)],
    )
