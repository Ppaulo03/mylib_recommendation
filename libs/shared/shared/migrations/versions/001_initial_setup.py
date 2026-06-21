"""initial setup"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.execute("CREATE SCHEMA IF NOT EXISTS extensions")
    op.execute('CREATE EXTENSION IF NOT EXISTS "unaccent" WITH SCHEMA extensions')
    op.execute('CREATE EXTENSION IF NOT EXISTS "pg_trgm" WITH SCHEMA extensions')
    op.execute('CREATE EXTENSION IF NOT EXISTS "uuid-ossp" WITH SCHEMA extensions')
    op.execute(
        "DO $$ BEGIN EXECUTE 'ALTER DATABASE ' || current_database() || ' SET search_path TO public, extensions'; END $$;"
    )

    op.execute("""
        DO $$ BEGIN
            IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'media_type') THEN
                CREATE TYPE media_type AS ENUM ('movie', 'series', 'game', 'anime', 'manga');
            END IF;
        END $$;
    """)

    op.execute("""
        DO $$ BEGIN
            IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'interaction_status') THEN
                CREATE TYPE interaction_status AS ENUM ('planned', 'in_progress', 'completed', 'abandoned', 'on_hold');
            END IF;
        END $$;
    """)

    op.execute("""
        CREATE OR REPLACE FUNCTION public.handle_updated_at()
        RETURNS TRIGGER AS $body$
        BEGIN
            NEW.updated_at = NOW();
            RETURN NEW;
        END;
        $body$ LANGUAGE plpgsql SECURITY DEFINER SET search_path = public;
    """)

    op.execute("""
        CREATE OR REPLACE FUNCTION public.handle_medias_search_indexing()
        RETURNS TRIGGER AS $body$
        DECLARE
            combined_titles TEXT;
        BEGIN
            combined_titles := NEW.title_primary || ' ' || array_to_string(NEW.alternative_titles, ' ');
            NEW.search_vector :=
                setweight(to_tsvector('simple', extensions.unaccent(COALESCE(NEW.title_primary, ''))), 'A') ||
                setweight(to_tsvector('simple', extensions.unaccent(COALESCE(array_to_string(NEW.alternative_titles, ' '), ''))), 'B');
            NEW.search_text_simple := lower(extensions.unaccent(combined_titles));
            RETURN NEW;
        END;
        $body$ LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, extensions;
    """)

    op.create_table(
        "medias",
        sa.Column("id", sa.UUID(), server_default=sa.text("extensions.uuid_generate_v4()"), nullable=False),
        sa.Column("category", postgresql.ENUM(name="media_type", create_type=False), nullable=False),
        sa.Column("slug", sa.Text(), nullable=False),
        sa.Column("title_primary", sa.Text(), nullable=False),
        sa.Column("description_text", sa.Text(), nullable=True),
        sa.Column("release_year", sa.Integer(), nullable=True),
        sa.Column("image_url", sa.Text(), nullable=True),
        sa.Column("metadata", postgresql.JSONB(), server_default="{}", nullable=False),
        sa.Column("rating_avg", sa.Numeric(3, 2), server_default="0", nullable=False),
        sa.Column("rating_adjusted", sa.Numeric(3, 2), server_default="0", nullable=False),
        sa.Column("num_ratings", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("popularity", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("alternative_titles", postgresql.ARRAY(sa.Text()), server_default="{}"),
        sa.Column("external_ids", postgresql.ARRAY(sa.Text()), server_default=sa.text("'{}'::text[]"), nullable=False),
        sa.Column("content_rating", sa.String(10), nullable=True),
        sa.Column("is_translated", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("vector_indexed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("search_vector", postgresql.TSVECTOR, nullable=True),
        sa.Column("search_text_simple", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("category", "title_primary", "release_year", name="unq_media_identity"),
        sa.CheckConstraint("rating_avg >= 0 AND rating_avg <= 5", name="check_rating_range"),
    )

    op.execute("""
        CREATE TRIGGER trg_medias_search_indexing
        BEFORE INSERT OR UPDATE ON public.medias
        FOR EACH ROW EXECUTE FUNCTION public.handle_medias_search_indexing();
    """)

    op.execute("CREATE INDEX idx_medias_search_gin ON public.medias USING GIN (search_vector)")
    op.execute("CREATE INDEX idx_medias_trgm_simple ON public.medias USING GIN (search_text_simple extensions.gin_trgm_ops)")
    op.execute("CREATE INDEX idx_medias_category_rating ON public.medias (category, rating_avg DESC NULLS LAST)")

    op.create_table(
        "genres",
        sa.Column("id", sa.UUID(), server_default=sa.text("extensions.uuid_generate_v4()"), nullable=False),
        sa.Column("name_text", sa.Text(), nullable=False),
        sa.Column("slug", sa.Text(), nullable=False),
        sa.Column("scope", sa.Text(), nullable=False),
        sa.Column("media_type", postgresql.ENUM(name="media_type", create_type=False), nullable=False),
        sa.Column("parent_id", sa.UUID(), sa.ForeignKey("genres.id", ondelete="SET NULL"), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("slug"),
        sa.UniqueConstraint("name_text", "scope", "media_type", name="unq_genre_name_scope"),
        sa.CheckConstraint("scope IN ('specific', 'global')", name="check_genre_scope"),
    )

    op.create_table(
        "genre_mappings",
        sa.Column("specific_genre_id", sa.UUID(), sa.ForeignKey("genres.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("global_genre_id", sa.UUID(), sa.ForeignKey("genres.id", ondelete="CASCADE"), primary_key=True),
    )

    op.create_table(
        "media_genres",
        sa.Column("media_id", sa.UUID(), sa.ForeignKey("medias.id", ondelete="CASCADE"), nullable=False),
        sa.Column("genre_id", sa.UUID(), sa.ForeignKey("genres.id", ondelete="CASCADE"), nullable=False),
        sa.PrimaryKeyConstraint("media_id", "genre_id"),
    )

    op.create_table(
        "user_interactions",
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("media_id", sa.UUID(), sa.ForeignKey("medias.id", ondelete="CASCADE"), nullable=False),
        sa.Column("media_type", postgresql.ENUM(name="media_type", create_type=False), nullable=False),
        sa.Column("status", postgresql.ENUM(name="interaction_status", create_type=False), server_default=sa.text("'planned'"), nullable=False),
        sa.Column("current_progress", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("rating", sa.Numeric(precision=3, scale=2), nullable=True),
        sa.Column("is_favorite", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("review", sa.Text(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("rating >= 0 AND rating <= 5", name="check_interaction_rating_range"),
        sa.PrimaryKeyConstraint("user_id", "media_id"),
    )

    op.execute("""
        CREATE TRIGGER trg_user_interactions_updated_at
        BEFORE UPDATE ON public.user_interactions
        FOR EACH ROW EXECUTE FUNCTION public.handle_updated_at();
    """)


def downgrade():
    op.drop_table("user_interactions")
    op.drop_table("media_genres")
    op.drop_table("genre_mappings")
    op.drop_table("genres")
    op.drop_table("medias")
    op.execute("DROP FUNCTION IF EXISTS public.handle_medias_search_indexing")
    op.execute("DROP FUNCTION IF EXISTS public.handle_updated_at")
    op.execute("DROP TYPE IF EXISTS interaction_status")
    op.execute("DROP TYPE IF EXISTS media_type")
