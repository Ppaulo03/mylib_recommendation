SELECT
    category::text,
    percentile_cont(0.95) WITHIN GROUP (ORDER BY num_ratings) as m,
    AVG(rating_avg) as c,
    COUNT(*) as total_items
FROM public.medias
GROUP BY category;
