INSERT INTO public.media_genres (media_id, genre_id)
SELECT t.m_id::uuid, t.g_id::uuid
FROM unnest(
    CAST(:m_ids AS text[]),
    CAST(:g_ids AS text[])
) AS t(m_id, g_id)
ON CONFLICT DO NOTHING;
