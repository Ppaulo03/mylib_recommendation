WITH batch_ids AS (
    SELECT id, rating_adjusted 
    FROM public.medias
    WHERE category = CAST(:category AS media_type)
    ORDER BY id ASC
    LIMIT :batch_size OFFSET :offset
),
category_limits AS (
    -- Busca o min/max global da categoria específica para normalizar o lote de forma justa
    SELECT 
        MIN(rating_adjusted) as min_score,
        MAX(rating_adjusted) as max_score
    FROM public.medias
    WHERE category = CAST(:category AS media_type)
),
to_update AS (
    SELECT 
        b.id,
        COALESCE(
            ((b.rating_adjusted - cl.min_score) / NULLIF(cl.max_score - cl.min_score, 0)) * 100,
            0
        ) as new_popularity
    FROM batch_ids b
    CROSS JOIN category_limits cl
),
updated AS (
    UPDATE public.medias
    SET popularity = to_update.new_popularity
    FROM to_update
    WHERE public.medias.id = to_update.id
    RETURNING public.medias.id
)
SELECT COUNT(*) as count FROM updated;
