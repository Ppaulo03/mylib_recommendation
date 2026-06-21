from pathlib import Path
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


class BaseRepository:
    """Classe base para repositórios com utilitários de carregamento de SQL."""

    def __init__(self, session: AsyncSession, queries_dir: str | Path) -> None:
        """Inicializa com a sessão e o diretório base de queries."""
        self.session = session
        if isinstance(queries_dir, Path):
            self._queries_path = queries_dir
        else:
            self._queries_path = Path(__file__).parent / "queries" / queries_dir

    def _load_sql(self, filename: str) -> Any:
        """Carrega e prepara uma query SQL a partir de um arquivo."""
        path = self._queries_path / filename
        if not path.exists():
            # Tenta busca recursiva se não achar direto (útil para subpastas de social)
            found = list(self._queries_path.glob(f"**/{filename}"))
            if found:
                path = found[0]
            else:
                msg = f"SQL file not found: {filename} in {self._queries_path}"
                raise FileNotFoundError(msg)
        return text(path.read_text())
