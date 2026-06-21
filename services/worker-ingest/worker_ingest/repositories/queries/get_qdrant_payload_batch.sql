SELECT
    id,
    slug,
    category::text as category,
    title_primary,
    description_text,
    image_url,
    release_year,
    rating_avg,
    rating_adjusted,
    num_ratings,
    popularity,
    content_rating,
    updated_at
FROM public.medias
WHERE (CAST(:cursor_id AS uuid) IS NULL OR id > CAST(:cursor_id AS uuid))
ORDER BY id ASC
LIMIT :limit;
