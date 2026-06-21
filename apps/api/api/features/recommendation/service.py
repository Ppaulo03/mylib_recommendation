import asyncio
from typing import Any
from uuid import UUID

import numpy as np
from sqlalchemy.ext.asyncio import AsyncSession

from api.core.exceptions import RecommendationSeedNotFoundError
from api.features.recommendation.ports import VectorSearchPort
from shared.database.base import MediaType
from shared.schemas.recommendation import RecommendationItem, RecommendationResponse


class RecommendationService:
    def __init__(
        self,
        session: AsyncSession,
        vector_search: VectorSearchPort,
        rating_micro_boost: float = 0.1,
        rating_scale_max: float = 5.0,
    ) -> None:
        self._session = session
        self._vector_search = vector_search
        self._rating_micro_boost = rating_micro_boost
        self._rating_scale_max = rating_scale_max

    async def recommend_for_seeds(
        self,
        seed_ids: list[UUID],
        category: MediaType | None,
        limit: int,
    ) -> RecommendationResponse:
        """Generate recommendations by averaging the vectors of all seed items."""
        records = await self._vector_search.retrieve_vectors([str(sid) for sid in seed_ids])

        vectors, pop_values = [], []
        for rec in records:
            if rec["vector"]:
                vectors.append(np.asarray(rec["vector"], dtype=np.float32))
                pop = (rec["payload"] or {}).get("popularity")
                if pop is not None:
                    pop_values.append(float(pop))

        if not vectors:
            raise RecommendationSeedNotFoundError

        query_vector = np.mean(np.vstack(vectors), axis=0)
        norm = np.linalg.norm(query_vector)
        if norm > 0:
            query_vector = query_vector / norm

        target_popularity = float(np.mean(pop_values)) if pop_values else None
        seed_set = {str(sid) for sid in seed_ids}

        categories = [category.value] if category else [m.value for m in MediaType]
        search_limit = max(limit * 25, limit)

        vector_search_results = await asyncio.gather(
            *[
                self._vector_search.query_by_vector(
                    vector=query_vector.tolist(),
                    category=cat,
                    limit=search_limit,
                )
                for cat in categories
            ]
        )

        recommendations_by_category: dict[str, list[RecommendationItem]] = {}
        for cat, results in zip(categories, vector_search_results, strict=True):
            items: list[RecommendationItem] = []
            for res in results:
                media_id_str = res["id"]
                if media_id_str in seed_set:
                    continue
                payload = res["payload"] or {}
                raw_category = payload.get("category")
                if not raw_category:
                    continue
                items.append(
                    RecommendationItem(
                        media_id=UUID(media_id_str),
                        title_primary=payload.get("title_primary") or "",
                        media_type=MediaType(raw_category),
                        image_url=payload.get("image_url"),
                        score=self._calculate_boosted_score(
                            vector_score=res["score"],
                            rating_avg=payload.get("rating_adjusted"),
                            item_popularity=payload.get("popularity"),
                            target_popularity=target_popularity,
                        ),
                    )
                )
            items.sort(key=lambda x: x.score, reverse=True)
            recommendations_by_category[cat] = items[:limit]

        return RecommendationResponse(
            items=(
                recommendations_by_category.get(category.value, [])
                if category
                else recommendations_by_category
            ),
            seed_media_id=seed_ids[0] if len(seed_ids) == 1 else None,
        )

    def _calculate_boosted_score(
        self,
        vector_score: float,
        rating_avg: Any,
        item_popularity: Any,
        target_popularity: float | None = None,
    ) -> float:
        boost_factor = 1.0
        try:
            rating = float(rating_avg or 0)
            normalized_rating = min(max(rating / self._rating_scale_max, 0.0), 1.0)
            boost_factor += self._rating_micro_boost * normalized_rating
        except (TypeError, ValueError):
            pass
        if target_popularity is not None:
            try:
                pop = float(item_popularity or 0)
                diff = pop - target_popularity
                boost_factor += 0.15 * np.exp(-(diff**2) / (2 * (20.0**2)))
            except (TypeError, ValueError):
                pass
        return vector_score * boost_factor
