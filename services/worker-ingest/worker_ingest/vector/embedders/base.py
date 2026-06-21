"""Abstract base for multimodal embedding providers."""

from abc import ABC, abstractmethod

import numpy as np


class MultimodalEmbedder(ABC):
    """Abstract base for multimodal text and image encoders."""

    @property
    @abstractmethod
    def vector_size(self) -> int:
        """Get embedding vector dimensionality."""
        raise NotImplementedError

    @abstractmethod
    async def encode_texts(self, texts: list[str]) -> np.ndarray:
        """Encode text strings to embedding vectors."""
        raise NotImplementedError

    @abstractmethod
    async def encode_images(self, images: list[bytes]) -> np.ndarray:
        """Encode image byte data to embedding vectors."""
        raise NotImplementedError
