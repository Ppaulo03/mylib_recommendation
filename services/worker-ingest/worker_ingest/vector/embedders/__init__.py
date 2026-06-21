"""Multimodal embedding providers."""

from .base import MultimodalEmbedder
from .sentence_st import ClipMultimodalEmbedder, SentenceTransformersMultimodalEmbedder
from .siglip import SigLIP2MultimodalEmbedder


def build_embedder(backend: str, model_name: str) -> MultimodalEmbedder:
    """
    Build multimodal embedder instances via factory.

    Raises:
        ValueError: If backend is not recognized.

    """
    normalized = backend.strip().lower()

    if normalized in {"sentence_transformers", "sentence-transformers", "st"}:
        return SentenceTransformersMultimodalEmbedder(model_name)

    if normalized in {"siglip2", "siglip"}:
        return SigLIP2MultimodalEmbedder(model_name)

    msg = (
        f"Unsupported embedding backend: '{backend}'. "
        "Use EMBEDDING_BACKEND=sentence_transformers or siglip2."
    )
    raise ValueError(msg)


__all__ = [
    "ClipMultimodalEmbedder",
    "MultimodalEmbedder",
    "SentenceTransformersMultimodalEmbedder",
    "SigLIP2MultimodalEmbedder",
    "build_embedder",
]
