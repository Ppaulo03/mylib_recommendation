SELECT COUNT(*) FROM public.medias WHERE category = CAST(:category AS media_type);
