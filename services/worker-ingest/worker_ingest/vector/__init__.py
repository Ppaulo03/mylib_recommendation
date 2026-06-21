"""
Vector ingestion facade.

Public surface:
  - VectorIngestor      (composition root, used by main.py)
  - MultimodalEmbedder  (base type, useful for type hints)
  - build_embedder      (factory, useful for testing/custom wiring)
"""

from typing import TYPE_CHECKING, Any

__all__ = ["MultimodalEmbedder", "VectorIngestor", "build_embedder"]


def __getattr__(name: str) -> Any:
    if name == "VectorIngestor":
        from .ingestor import VectorIngestor

        return VectorIngestor

    if name == "MultimodalEmbedder":
        from .embedders import MultimodalEmbedder

        return MultimodalEmbedder

    if name == "build_embedder":
        from .embedders import build_embedder

        return build_embedder

    raise AttributeError(name)


if TYPE_CHECKING:
    from .embedders import MultimodalEmbedder, build_embedder
    from .ingestor import VectorIngestor
