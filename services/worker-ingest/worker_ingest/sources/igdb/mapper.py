"""Mapping helpers to convert IGDB payloads into MediaCreate models."""

from datetime import datetime
from typing import Any

from shared.models.media import MediaType
from shared.schemas.media import MediaCreate


def normalize_igdb_rating(rating: float) -> float:
    """Convert IGDB 0-100 rating scale to local 0-5 scale."""
    if not rating:
        return 0.0
    return round(rating / 20, 2)


ESRB_MAP = {"E": "L", "E10": "10", "T": "12", "M": "16", "AO": "18"}
PEGI_MAP = {"3": "L", "7": "10", "8": "12", "16": "16", "18": "18", "!": "L"}


def extract_igdb_age_rating(game_data: dict[str, Any]) -> str:
    """Extract and normalize IGDB age rating to the local content rating format."""
    ratings = game_data.get("age_ratings", [])
    if not ratings:
        return "N/A"

    ratings_map = {}
    for r in ratings:
        org_id = r.get("organization")
        rating_obj = r.get("rating_category", {})
        rating_str = str(rating_obj.get("rating", ""))
        if org_id and rating_str:
            ratings_map[org_id] = rating_str
    if 6 in ratings_map:
        return ratings_map[6]
    elif 1 in ratings_map:
        return ESRB_MAP.get(ratings_map[1], "N/A")
    elif 2 in ratings_map:
        return PEGI_MAP.get(ratings_map[2], "N/A")
    return "N/A"


async def map_igdb_to_media(game_data: dict[str, Any]) -> MediaCreate:
    """Map an IGDB game record into a normalized media payload."""
    description_raw = game_data.get("summary", "")

    # 3. Processamento de dados locais (Enquanto a tradução viaja pela rede)
    release_date = game_data.get("first_release_date")
    year = datetime.fromtimestamp(release_date).year if release_date else None

    title = game_data.get("name", "")
    alt_names_raw = game_data.get("alternative_names", [])
    alternative_titles = [item.get("name") for item in alt_names_raw if item.get("name")]
    if title in alternative_titles:
        alternative_titles.remove(title)

    cover_url = game_data.get("cover", {}).get("url")
    if cover_url:
        # Troca para capa grande, garante HTTPS e usa formato WebP (mais leve)
        cover_url = f"https:{cover_url.replace('t_thumb', 't_cover_big')}"
        cover_url = cover_url.replace(".jpg", ".webp").replace(".png", ".webp")

    metadata = {
        "igdb_id": game_data.get("id"),
        "platforms": [p.get("name") for p in game_data.get("platforms", [])],
        "companies": [
            c.get("company", {}).get("name") for c in game_data.get("involved_companies", [])
        ],
    }

    return MediaCreate(
        category=MediaType.game,
        title_primary=title,
        is_translated=not bool(description_raw),
        alternative_titles=alternative_titles,
        slug=f"game-{game_data.get('slug')}",
        description_text=description_raw,
        release_year=year,
        image_url=cover_url,
        rating_avg=normalize_igdb_rating(game_data.get("total_rating") or 0),
        num_ratings=int(game_data.get("total_rating_count", 0) or 0),
        content_rating=extract_igdb_age_rating(game_data),
        metadata=metadata,
        external_ids=[str(game_data.get("id", ""))],
    )
