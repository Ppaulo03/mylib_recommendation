"""SentenceTransformers-based multimodal embedding encoder."""

import io
from typing import Any, cast

import numpy as np
from PIL import Image
from sentence_transformers import SentenceTransformer

from ...core.async_utils import run_sync_in_thread
from .base import MultimodalEmbedder


class SentenceTransformersMultimodalEmbedder(MultimodalEmbedder):
    """SentenceTransformers-based multimodal embedding encoder."""

    def __init__(self, model_name: str) -> None:
        """Load a SentenceTransformer model by name (lazy — loaded on first use)."""
        self.model_name = model_name
        self._model: SentenceTransformer | None = None
        self._vector_size: int | None = None

    def _get_model(self) -> SentenceTransformer:
        if self._model is None:
            self._model = SentenceTransformer(self.model_name)
        return self._model

    @property
    def vector_size(self) -> int:
        """Return the embedding dimension, probing the model if needed."""
        if self._vector_size is not None:
            return self._vector_size

        model = self._get_model()
        dim = model.get_sentence_embedding_dimension()
        if dim is None:
            probe = model.encode(
                ["vector size probe"],
                convert_to_numpy=True,
                normalize_embeddings=False,
            )
            dim = int(probe.shape[1])

        self._vector_size = int(dim)
        return self._vector_size

    def _encode_texts_sync(self, texts: list[str]) -> np.ndarray:
        model = self._get_model()
        encoded = cast(Any, model).encode(
            texts,
            convert_to_numpy=True,
            normalize_embeddings=True,
        )
        return np.asarray(encoded)

    async def encode_texts(self, texts: list[str]) -> np.ndarray:
        """Encode texts to L2-normalised embeddings using SentenceTransformers."""
        return await run_sync_in_thread(self._encode_texts_sync, texts)

    def _encode_images_sync(self, images: list[bytes]) -> np.ndarray:
        model = self._get_model()
        pil_images = [Image.open(io.BytesIO(content)).convert("RGB") for content in images]
        encoded = cast(Any, model).encode(
            pil_images,
            convert_to_numpy=True,
            normalize_embeddings=True,
        )
        return np.asarray(encoded)

    async def encode_images(self, images: list[bytes]) -> np.ndarray:
        """Encode PIL-compatible image bytes to L2-normalised embeddings."""
        return await run_sync_in_thread(self._encode_images_sync, images)


# Backward compatibility alias
ClipMultimodalEmbedder = SentenceTransformersMultimodalEmbedder
