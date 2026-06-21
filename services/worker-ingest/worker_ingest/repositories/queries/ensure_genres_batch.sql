INSERT INTO public.genres (name_text, slug, scope, media_type)
SELECT 
    t.name_text, 
    t.slug, 
    t.scope, 
    t.m_type::public.media_type -- Cast para o seu ENUM customizado
FROM unnest(
    CAST(:names AS text[]), 
    CAST(:slugs AS text[]), 
    CAST(:scopes AS text[]), 
    CAST(:types AS text[])
) AS t(name_text, slug, scope, m_type)
ON CONFLICT (slug) DO UPDATE SET name_text = EXCLUDED.name_text
RETURNING slug, id;