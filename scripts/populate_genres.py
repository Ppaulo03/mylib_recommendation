import asyncio
import json
import sys
from pathlib import Path

from dotenv import load_dotenv
from loguru import logger
from slugify import slugify
from sqlalchemy.dialects.postgresql import insert

# Setup paths
ROOT_DIR = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT_DIR / "libs" / "shared"))

# Carrega o .env explicitamente
load_dotenv(ROOT_DIR / ".env")

from shared.database.base import MediaType  # noqa: E402
from shared.database.connection import db_manager  # noqa: E402
from shared.models.genre import Genre, genre_mappings  # noqa: E402

GENRES_FILE = ROOT_DIR / "macrogenres.json"

MEDIA_TYPE_MAP = {
    "movies": MediaType.movie,
    "series": MediaType.series,
    "games": MediaType.game,
    "manga": MediaType.manga,
    "anime": MediaType.anime,
}


async def populate_genres():
    """Lê macrogenres.json e popula a tabela de gêneros e mapeamentos."""
    if not GENRES_FILE.exists():
        logger.error(f"Arquivo {GENRES_FILE} não encontrado em {GENRES_FILE.absolute()}")
        return

    logger.info(f"Lendo gêneros de: {GENRES_FILE}")
    with open(GENRES_FILE, encoding="utf-8") as f:
        macro_genres_data = json.load(f)

    async with db_manager.get_session() as session:
        total_macros = 0
        total_specifics = 0
        total_mappings = 0

        for macro_name, media_mappings in macro_genres_data.items():
            logger.info(f"Processando macro-gênero: {macro_name}")

            for media_key, specific_names in media_mappings.items():
                if media_key not in MEDIA_TYPE_MAP:
                    logger.warning(f"Tipo de mídia desconhecido no JSON: {media_key}")
                    continue

                media_type = MEDIA_TYPE_MAP[media_key]

                global_slug = slugify(f"global-{media_type.value}-{macro_name}")

                global_stmt = (
                    insert(Genre)
                    .values(
                        name_text=macro_name,
                        slug=global_slug,
                        scope="global",
                        media_type=media_type,
                    )
                    .on_conflict_do_update(
                        constraint="unq_genre_name_scope", set_={"name_text": macro_name}
                    )
                    .returning(Genre.id)
                )

                res = await session.execute(global_stmt)
                global_id = res.scalar_one()
                total_macros += 1

                for spec_name in specific_names:
                    from sqlalchemy import select

                    spec_query = select(Genre.id).where(
                        Genre.name_text == spec_name,
                        Genre.scope == "specific",
                        Genre.media_type == media_type,
                    )
                    spec_res = await session.execute(spec_query)
                    spec_id = spec_res.scalar_one_or_none()

                    if not spec_id:
                        logger.warning(
                            "Gênero específico não encontrado no banco: [{}] {}",
                            media_type.value,
                            spec_name,
                        )
                        continue

                    map_stmt = (
                        insert(genre_mappings)
                        .values(specific_genre_id=spec_id, global_genre_id=global_id)
                        .on_conflict_do_nothing()
                    )

                    await session.execute(map_stmt)
                    total_mappings += 1
                    total_specifics += 1

        await session.commit()

    logger.success("População de gêneros concluída com sucesso!")
    logger.info(
        "Resumo: {} macro-gêneros processados, {} mapeamentos realizados.",
        total_macros,
        total_specifics,
    )


async def main():
    """Função de entrada principal."""
    try:
        await populate_genres()
    finally:
        await db_manager.close()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except Exception as e:  # noqa: BLE001
        logger.exception(f"Erro fatal ao executar script: {e}")
        sys.exit(1)
