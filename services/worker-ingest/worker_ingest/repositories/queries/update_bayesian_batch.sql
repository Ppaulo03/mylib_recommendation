WITH batch_ids AS (
    SELECT id FROM public.medias
    WHERE category = CAST(:category AS media_type)
    ORDER BY id ASC
    LIMIT :batch_size OFFSET :offset
),
to_update AS (
    SELECT m.id,
        CASE
            WHEN (m.num_ratings + :m) > 0 THEN
                ((m.num_ratings::float / (m.num_ratings::float + :m)) * m.rating_avg::float) +
                ((:m / (m.num_ratings::float + :m)) * :c)
            ELSE 0
        END as bayesian
    FROM public.medias m
    WHERE m.id IN (SELECT id FROM batch_ids)
),
updated AS (
    UPDATE public.medias
    SET
        rating_adjusted = to_update.bayesian,
        updated_at = NOW()
    FROM to_update
    WHERE public.medias.id = to_update.id
    RETURNING public.medias.id
)
SELECT COUNT(*) as count FROM updated;
