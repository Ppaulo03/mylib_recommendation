SELECT
    m.id,
    m.title_primary,
    m.category,
    m.image_url,
    m.description_text,
    m.release_year,
    m.metadata,
    m.content_rating,
    
    (SELECT json_agg(DISTINCT g_spec.name_text) 
     FROM public.media_genres mg
     JOIN public.genres g_spec ON mg.genre_id = g_spec.id
     WHERE mg.media_id = m.id) AS specific_genres,

    (SELECT json_agg(DISTINCT g_global.name_text)
     FROM public.media_genres mg
     JOIN public.genre_mappings gm ON mg.genre_id = gm.specific_genre_id
     JOIN public.genres g_global ON gm.global_genre_id = g_global.id
     WHERE mg.media_id = m.id) AS global_genres

FROM public.medias m
WHERE m.id = :media_id;