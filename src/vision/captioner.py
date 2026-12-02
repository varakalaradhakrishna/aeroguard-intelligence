"""Optional Hugging Face Transformers image captioning wrapper."""

from __future__ import annotations

from pathlib import Path
from typing import Tuple

from PIL import Image

from src.utilities.logger import get_logger

logger = get_logger(__name__)


class ImageCaptioner:
    """Optional CPU-compatible image captioner using Hugging Face Transformers."""

    def __init__(self, model_name: str = "Salesforce/blip-image-captioning-base", enabled: bool = False) -> None:
        self.model_name = model_name
        self.enabled = enabled
        self._pipeline = None
        self._status = "disabled" if not enabled else "not_loaded"

    @property
    def status(self) -> str:
        return self._status

    def _ensure_loaded(self) -> bool:
        if not self.enabled:
            self._status = "disabled"
            return False
        if self._pipeline is not None:
            return True
        try:
            from transformers import pipeline

            self._pipeline = pipeline("image-to-text", model=self.model_name, device=-1)
            self._status = f"loaded ({self.model_name})"
            return True
        except Exception as exc:
            self._status = f"unavailable ({exc})"
            logger.warning("VLM captioner unavailable: %s", exc)
            return False

    def describe_frame(self, image_path: str | Path) -> Tuple[str, str]:
        """Return (caption, model_name). Never fabricates captions when VLM is disabled/unavailable."""
        if not self.enabled:
            return "", "disabled"
        if not self._ensure_loaded():
            return "", self._status
        try:
            with Image.open(image_path) as img:
                rgb_img = img.convert("RGB")
                out = self._pipeline(rgb_img, max_new_tokens=36)
            if out and isinstance(out, list) and "generated_text" in out[0]:
                return str(out[0]["generated_text"]).strip(), self.model_name
            return "", self.model_name
        except Exception as exc:
            logger.warning("Caption inference failed for %s: %s", image_path, exc)
            return "", f"error ({exc})"
