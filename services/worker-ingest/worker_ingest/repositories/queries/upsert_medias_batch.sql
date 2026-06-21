INSERT INTO public.medias (
    category, slug, title_primary, is_translated, description_text,
    release_year, image_url, rating_avg, metadata, alternative_titles,
    content_rating, external_ids, num_ratings
)
SELECT
    t.cat::public.media_type,
    t.slug, 
    t.title,
    t.is_trans,
    t.descr, 
    t.year, 
    t.img, 
    t.rate,
    t.meta::jsonb,
    (SELECT ARRAY(SELECT jsonb_array_elements_text(t.alts::jsonb))),
    t.c_rating,
    (SELECT ARRAY(SELECT jsonb_array_elements_text(t.ext_ids::jsonb))),
    t.n_ratings
FROM unnest(
    CAST(:categories AS text[]),
    CAST(:slugs AS text[]),
    CAST(:titles AS text[]),
    CAST(:is_translated AS boolean[]),
    CAST(:descriptions AS text[]),
    CAST(:years AS integer[]),
    CAST(:images AS text[]),
    CAST(:ratings AS float[]),
    CAST(:num_ratings AS integer[]),
    CAST(:metadatas AS text[]),
    CAST(:alt_titles AS text[]),
    CAST(:content_ratings AS text[]),
    CAST(:external_ids AS text[])
) AS t(cat, slug, title, is_trans, descr, year, img, rate, n_ratings, meta, alts, c_rating, ext_ids)
ON CONFLICT ON CONSTRAINT unq_media_identity
DO UPDATE SET
    rating_avg = EXCLUDED.rating_avg,
    num_ratings = EXCLUDED.num_ratings,
    is_translated = EXCLUDED.is_translated OR public.medias.is_translated,
    description_text = CASE 
        WHEN EXCLUDED.is_translated THEN EXCLUDED.description_text 
        ELSE COALESCE(public.medias.description_text, EXCLUDED.description_text)
    END,
    metadata = public.medias.metadata || EXCLUDED.metadata,
    alternative_titles = EXCLUDED.alternative_titles,
    content_rating = EXCLUDED.content_rating,
    external_ids = EXCLUDED.external_ids,
    updated_at = NOW()
WHERE public.medias.slug = EXCLUDED.slug
RETURNING slug, id;