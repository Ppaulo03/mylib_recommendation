"""Mapper for MyAnimeList manga data to MediaCreate schema."""

from typing import Any, Literal

from slugify import slugify

from shared.models.media import MediaType
from shared.schemas.media import MediaCreate


def get_manga_rating(data: dict[str, Any]) -> Literal["L", "10", "12", "16", "18", "N/A"]:
    """Determine appropriate manga content rating based on metadata."""
    try:
        if data.get("rating") == "Rx":
            return "18"

        all_tags = set()
        for g in data.get("genres", []):
            all_tags.add(g["name"])
        for t in data.get("themes", []):
            all_tags.add(t["name"])
        for e in data.get("explicit_genres", []):
            all_tags.add(e["name"])

        genres = [g["name"] for g in data.get("genres", [])]
        if "Hentai" in genres or "Erotica" in genres or "Adult" in genres:
            return "18"

        if "Gore" in all_tags:
            return "18"

        if "Ecchi" in all_tags or "Horror" in all_tags:
            return "16"

        demographics = [d["name"] for d in data.get("demographics", [])]
        if "Seinen" in demographics or "Josei" in demographics:
            return "16"
        elif "Shounen" in demographics or "Shoujo" in demographics:
            return "12"
        elif "Kids" in demographics:
            return "L"
        else:
            return "N/A"
    except Exception:  # noqa: BLE001
        return "N/A"


async def map_manga_to_media(mal_details: dict[str, Any]) -> MediaCreate | None:
    """Map MyAnimeList manga data to MediaCreate schema."""
    manga_id = mal_details.get("mal_id", 0)
    synopsis = mal_details.get("synopsis", "")

    year = mal_details.get("published", {}).get("prop", {}).get("from", {}).get("year")
    content_rating = get_manga_rating(mal_details)
    rating_avg = round((mal_details.get("score", 0) or 0) / 2, 2)
    num_ratings = int(mal_details.get("scored_by", 0) or 0)

    title_primary = mal_details.get("title_english") or mal_details.get("title", "")
    alternative_titles = [alt_title.get("title") for alt_title in mal_details.get("titles", [])]
    if title_primary in alternative_titles:
        alternative_titles.remove(title_primary)

    metadata = {
        "mal_id": mal_details.get("mal_id", 0),
        "type": mal_details.get("type"),
        "status": mal_details.get("status"),
        "volumes": mal_details.get("volumes"),
        "chapters": mal_details.get("chapters"),
        "authors": [a["name"] for a in mal_details.get("authors", [])],
        "serializations": [s["name"] for s in mal_details.get("serializations", [])],
        "url": mal_details.get("url"),
    }

    return MediaCreate(
        category=MediaType.manga,
        slug=f"manga-{slugify(title_primary)}-{year}-{manga_id}",
        title_primary=title_primary,
        is_translated=not bool(synopsis),
        description_text=synopsis,
        release_year=year,
        image_url=mal_details.get("images", {}).get("jpg", {}).get("large_image_url"),
        rating_avg=rating_avg,
        num_ratings=num_ratings,
        content_rating=content_rating,
        metadata=metadata,
        alternative_titles=alternative_titles,
        external_ids=[str(manga_id)],
    )
