"""Mapper for TMDB movie data to MediaCreate schema."""

from typing import Any

from shared.database.base import MediaType
from shared.schemas.media import MediaCreate

from .._shared import TMDB_IMAGE_BASE, _build_slug, _normalize_rating


def _extract_movie_content_rating(data: dict[str, Any]) -> str:
    results = data.get("release_dates", {}).get("results", [])
    if not results:
        return "N/A"

    priority = {"BR": 1, "US": 2, "PT": 3, "GB": 4}
    best_rating = None
    best_priority = 99

    for r in results:
        country = r.get("iso_3166_1")
        if country in priority and priority[country] < best_priority:
            # For movies, certifications are nested inside a 'release_dates' list
            for rd in r.get("release_dates", []):
                if raw_cert := rd.get("certification"):
                    normalized = _normalize_rating(raw_cert, country)
                    if normalized != "N/A":
                        best_rating = normalized
                        best_priority = priority[country]
                        break
            if best_priority == 1:
                break

    return best_rating or "N/A"


async def map_movie_to_media(data: dict[str, Any]) -> MediaCreate:
    """Map TMDB movie data to MediaCreate schema."""
    raw_date = data.get("release_date", "")
    year = int(raw_date.split("-")[0]) if raw_date else 0
    title = data.get("title", "")
    tmdb_id = data.get("id", 0)
    poster = data.get("poster_path")

    crew = data.get("credits", {}).get("crew", [])
    director = next((p["name"] for p in crew if p["job"] == "Director"), None)

    alternative_titles = list(
        (
            {
                t.get("data", {}).get("title")
                for t in data.get("translations", {}).get("translations", [])
                if t.get("data", {}).get("title")
            }
            | {data.get("original_title")}
        )
        - {title}
    )
    alternative_titles = [v for v in alternative_titles if isinstance(v, str)]

    return MediaCreate(
        category=MediaType.movie,
        slug=_build_slug(title, year, tmdb_id),
        title_primary=title,
        is_translated=True,
        description_text=data.get("overview", ""),
        release_year=year,
        image_url=f"{TMDB_IMAGE_BASE}{poster}" if poster else None,
        rating_avg=round(data.get("vote_average", 0) / 2, 2),
        num_ratings=int(data.get("vote_count", 0) or 0),
        alternative_titles=alternative_titles,
        content_rating=_extract_movie_content_rating(data),
        metadata={
            "tmdb_id": tmdb_id,
            "runtime": data.get("runtime"),
            "director": director,
            "cast": [p["name"] for p in data.get("credits", {}).get("cast", [])[:5]],
        },
        external_ids=[str(tmdb_id)],
    )
