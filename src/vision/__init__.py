"""Computer vision object detection and optional VLM image captioning."""

from src.vision.captioner import ImageCaptioner
from src.vision.detector import (
    DetectionResult,
    ObjectDetectorService,
    estimate_dominant_color,
    render_annotated_frame,
)

__all__ = [
    "DetectionResult",
    "ImageCaptioner",
    "ObjectDetectorService",
    "estimate_dominant_color",
    "render_annotated_frame",
]
