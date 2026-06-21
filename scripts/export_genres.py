import asyncio
import json
from collections import defaultdict
from pathlib import Path

from loguru import logger
from sqlalchemy import select

from shared.database.connection import db_manager
from shared.models.genre import Genre


async def export_specific_genres():
    """Busca gêneros específicos no banco e exporta para um JSON organizado."""
    output_path = Path(__file__).parent / "specific_genres.json"

    logger.info("Iniciando exportação de gêneros específicos...")

    try:
        async with db_manager.get_session() as session:
            # Query para buscar todos os gêneros com escopo específico
            query = select(Genre).where(Genre.scope == "specific")
            result = await session.execute(query)
            genres = result.scalars().all()

            if not genres:
                logger.warning("Nenhum gênero específico encontrado no banco de dados.")
                return

            data = defaultdict(list)
            for genre in genres:
                data[genre.media_type.value].append(
                    {
                        "id": str(genre.id),
                        "name_text": genre.name_text,
                    }
                )

            # Ordena os nomes alfabeticamente dentro de cada categoria
            for media_type in data:
                data[media_type].sort(key=lambda x: x["name_text"])

            # Salva o arquivo JSON
            with open(output_path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=4, ensure_ascii=False)

            logger.success(f"Exportação concluída! Arquivo gerado em: {output_path}")
            logger.info(f"Total de gêneros exportados: {len(genres)}")

    except Exception as e:
        logger.error(f"Erro durante a exportação: {e}")
        raise


if __name__ == "__main__":
    asyncio.run(export_specific_genres())
