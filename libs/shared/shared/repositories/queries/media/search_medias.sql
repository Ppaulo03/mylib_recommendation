WITH search_params AS (
    SELECT 
        websearch_to_tsquery('simple', extensions.unaccent(:query_str)) as fts_query,
        lower(extensions.unaccent(:query_str)) as plain_query
),
candidates AS (
    -- Combine multiple techniques for speed and quality
    SELECT * FROM (
        -- 1. Full Text Search (Fast and precise for words)
        SELECT m.id, m.title_primary, m.category, m.release_year, m.image_url, m.slug,
               m.search_vector, m.search_text_simple, m.popularity, m.rating_avg
        FROM public.medias m, search_params p
        WHERE 
            (CAST(:category AS public.media_type) IS NULL OR m.category = CAST(:category AS public.media_type))
            AND (m.search_vector @@ p.fts_query)
        
        UNION
        
        -- 2. Substring Match (Extremely fast with GIN trigram)
        SELECT m.id, m.title_primary, m.category, m.release_year, m.image_url, m.slug,
               m.search_vector, m.search_text_simple, m.popularity, m.rating_avg
        FROM public.medias m, search_params p
        WHERE 
            (CAST(:category AS public.media_type) IS NULL OR m.category = CAST(:category AS public.media_type))
            AND (m.search_text_simple ILIKE '%' || p.plain_query || '%')

        UNION
        
        -- 3. Fuzzy Similarity (Handles discrepancies/typos)
        SELECT m.id, m.title_primary, m.category, m.release_year, m.image_url, m.slug,
               m.search_vector, m.search_text_simple, m.popularity, m.rating_avg
        FROM public.medias m, search_params p
        WHERE 
            (CAST(:category AS public.media_type) IS NULL OR m.category = CAST(:category AS public.media_type))
            AND (m.search_text_simple % p.plain_query)
    ) as combined_results
    ORDER BY popularity DESC -- Ensure most popular candidates make it into the pool
    LIMIT 1000
)
SELECT 
    c.id, c.title_primary, c.category, c.release_year, c.image_url, c.slug,
    (
        ( (ts_rank_cd(c.search_vector, p.fts_query) * 0.1) + 
          (extensions.word_similarity(c.title_primary, p.plain_query) * 0.5) +
          (extensions.similarity(c.title_primary, p.plain_query) * 0.4)
        ) * (1.0 + LOG(1 + c.popularity) * 0.1) * (1.0 + (COALESCE(c.rating_avg, 0) / 10.0))
    ) as relevance,
    COUNT(*) OVER() as total_count
FROM candidates c, search_params p
ORDER BY relevance DESC, c.release_year DESC
LIMIT :limit OFFSET :offset;
