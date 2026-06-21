"""Mapper for MyAnimeList anime data to MediaCreate schema."""

from typing import Any

from loguru import logger
from slugify import slugify

from shared.models.media import MediaType
from shared.schemas.media import MediaCreate

from .._shared import PROCESSED_MAL_IDS, MALIngestClient, normalize_mal_rating


async def fetch_full_family_tree(
    start_id: int,
    seasons: dict[str, dict[str, Any]],
    visited: set[int],
    client: MALIngestClient,
) -> None:
    """Fetch and map full anime family tree including sequels and prequels."""
    queue = [start_id]
    valid_relations = {"prequel", "sequel"}
    while queue:
        current_id = queue.pop(0)
        if current_id in visited:
            continue

        visited.add(current_id)
        PROCESSED_MAL_IDS.add(current_id)
        details = await client.fetch_anime_details(current_id)
        if not details:
            continue

        title = details.get("title", "")
        year = details.get("aired", {}).get("prop", {}).get("from", {}).get("year")

        seasons[title] = {
            "mal_id": current_id,
            "year": int(year) if year and str(year).isdigit() else None,
            "episodes": details.get("episodes", 0),
            "status": details.get("status", ""),
            "score": round((details.get("score", 0) or 0) / 2, 2),
            "scored_by": int(details.get("scored_by", 0) or 0),
            "type": details.get("type", ""),
            "synopsis": details.get("synopsis", ""),
            "rating": details.get("rating", ""),
            "images": details.get("images", {}),
            "titles": details.get("titles", []),
            "title_english": details.get("title_english"),
        }

        for rel in details.get("relations", []):
            rel_type = rel.get("relation", "").lower()
            if rel_type in valid_relations:
                for entry in rel.get("entry", []):
                    if entry.get("type") == "anime":
                        new_id = entry.get("mal_id")
                        if new_id not in visited:
                            queue.append(new_id)


async def map_anime_to_media(mal_details: dict[str, Any]) -> MediaCreate | None:
    """Map MyAnimeList anime data to MediaCreate schema."""
    mal_type = mal_details.get("type", "")
    if mal_type not in {"TV", "ONA"}:
        return None

    start_id = mal_details.get("mal_id", 0)
    if start_id in PROCESSED_MAL_IDS:
        return None

    client = MALIngestClient()

    family_metadata: dict[str, dict[str, Any]] = {}
    visited: set[int] = set()
    try:
        await fetch_full_family_tree(start_id, family_metadata, visited, client)
    except TimeoutError as e:
        logger.error("Timeout fetching anime family for MAL ID {}: {}", start_id, e)
        return None
    except Exception as e:  # noqa: BLE001
        logger.error("Error fetching anime family for MAL ID {}: {}", start_id, e)
        return None
    if not family_metadata:
        return None

    sorted_family = sorted(family_metadata.values(), key=lambda x: int(x.get("year") or "9999"))
    core_anime = next(
        (a for a in sorted_family if a.get("type") in {"TV", "ONA"}), sorted_family[0]
    )
    core_id = core_anime["mal_id"]
    for member in family_metadata.values():
        PROCESSED_MAL_IDS.add(member["mal_id"])

    core_full_details = await client.fetch_anime_details(core_id)
    synopsis = core_full_details.get("synopsis", "")

    title_primary = core_full_details.get("title_english") or core_full_details.get("title", "")
    image_url = core_full_details.get("images", {}).get("jpg", {}).get("large_image_url")
    rating_avg = round(sum(a["score"] for a in family_metadata.values()) / len(family_metadata), 2)
    num_ratings = sum(int(a.get("scored_by", 0) or 0) for a in family_metadata.values())
    alternative_titles = [
        alt_title.get("title") for alt_title in core_full_details.get("titles", [])
    ]
    content_rating = normalize_mal_rating(core_full_details.get("rating", ""))

    external_ids = []
    for member in family_metadata.values():
        external_ids.append(str(member["mal_id"]))
        member_keys = {"mal_id", "title", "year", "episodes", "status", "studios", "duration"}
        for key in set(member.keys()) - member_keys:
            member.pop(key, None)

    return MediaCreate(
        category=MediaType.anime,
        slug=f"anime-{slugify(title_primary)}-{core_anime['year']}-{core_id}",
        title_primary=title_primary,
        is_translated=not bool(synopsis),
        description_text=synopsis,
        release_year=core_anime["year"],
        image_url=image_url,
        rating_avg=rating_avg,
        num_ratings=num_ratings,
        content_rating=content_rating,
        metadata=family_metadata,
        alternative_titles=alternative_titles,
        external_ids=external_ids,
    )
