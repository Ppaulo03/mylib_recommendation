"""SigLIP2 dual-encoder multimodal embedding model."""

import io
from typing import Any

import numpy as np
import torch
from PIL import Image
from transformers import AutoModel, AutoProcessor

from ...core.async_utils import run_sync_in_thread
from .base import MultimodalEmbedder


class SigLIP2MultimodalEmbedder(MultimodalEmbedder):
    """SigLIP2 dual-encoder multimodal embedding model."""

    def __init__(self, model_name: str) -> None:
        """Load a SigLIP2 dual-encoder model by name (lazy — loaded on first use)."""
        self.model_name = model_name
        self._model: Any | None = None
        self._processor: Any | None = None
        self._device = "cuda" if torch.cuda.is_available() else "cpu"

    def _get_model_and_processor(self) -> tuple[Any, Any]:
        if self._model is None or self._processor is None:
            dtype_str = "float32" if self._device == "cpu" else "float16"
            dtype = torch.float32 if self._device == "cpu" else torch.float16  # type: ignore
            try:
                self._model = AutoModel.from_pretrained(
                    self.model_name,
                    device_map=self._device,
                    torch_dtype=dtype_str,
                    ignore_mismatched_sizes=True,
                )
            except (ImportError, ValueError, RuntimeError):
                self._model = AutoModel.from_pretrained(
                    self.model_name,
                    torch_dtype=dtype,
                    ignore_mismatched_sizes=True,
                ).to(self._device)
            self._processor = AutoProcessor.from_pretrained(self.model_name)
        return self._model, self._processor

    @property
    def vector_size(self) -> int:
        """Return the vision encoder hidden size as the embedding dimension."""
        model, _ = self._get_model_and_processor()
        return int(model.config.vision_config.hidden_size)

    def _encode_texts_sync(self, texts: list[str]) -> np.ndarray:
        model, processor = self._get_model_and_processor()
        inputs = processor(
            text=texts,
            padding="max_length",
            max_length=64,
            truncation=True,
            return_tensors="pt",
        )
        inputs = {k: v.to(model.device) for k, v in inputs.items()}

        with torch.no_grad():
            outputs = model.get_text_features(**inputs)
            text_features = outputs.pooler_output if hasattr(outputs, "pooler_output") else outputs
            text_features = text_features / text_features.norm(p=2, dim=-1, keepdim=True)
            return text_features.cpu().numpy()

    async def encode_texts(self, texts: list[str]) -> np.ndarray:
        """Encode texts to L2-normalised embeddings using the SigLIP2 text encoder."""
        return await run_sync_in_thread(self._encode_texts_sync, texts)

    def _encode_images_sync(self, images: list[bytes]) -> np.ndarray:
        model, processor = self._get_model_and_processor()
        pil_images = [Image.open(io.BytesIO(content)).convert("RGB") for content in images]
        inputs = processor(images=pil_images, return_tensors="pt")
        inputs = {k: v.to(model.device) for k, v in inputs.items()}

        with torch.no_grad():
            outputs = model.get_image_features(**inputs)
            image_features = outputs.pooler_output if hasattr(outputs, "pooler_output") else outputs
            image_features = image_features / image_features.norm(p=2, dim=-1, keepdim=True)
            return image_features.cpu().numpy()

    async def encode_images(self, images: list[bytes]) -> np.ndarray:
        """Encode image bytes to L2-normalised embeddings using the SigLIP2 vision encoder."""
        return await run_sync_in_thread(self._encode_images_sync, images)
