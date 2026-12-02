"""Object detection service supporting Ultralytics YOLO and labeled simulated fixtures."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import cv2
import numpy as np

from src.utilities.logger import get_logger

logger = get_logger(__name__)

VEHICLE_LABELS = {"car", "truck", "bus", "motorcycle", "train"}
PERSON_LABELS = {"person"}


def map_label_to_category(label: str) -> str:
    """Map raw detector class label to AeroGuard security category."""
    norm = label.strip().lower()
    if norm in PERSON_LABELS:
        return "person"
    if norm in VEHICLE_LABELS:
        return "vehicle"
    return "other"


def estimate_dominant_color(image_bgr: np.ndarray, bbox: Tuple[int, int, int, int]) -> str:
    """Estimate dominant color inside a bounding box using real HSV pixel analysis."""
    h, w = image_bgr.shape[:2]
    x1, y1, x2, y2 = bbox
    x1, y1 = max(0, x1), max(0, y1)
    x2, y2 = min(w, x2), min(h, y2)
    if x2 <= x1 or y2 <= y1:
        return "unknown"

    crop = image_bgr[y1:y2, x1:x2]
    if crop.size == 0:
        return "unknown"

    # Focus on center 60% of crop to reduce background asphalt/grass bleed
    ch, cw = crop.shape[:2]
    cy1, cy2 = int(ch * 0.2), max(int(ch * 0.8), int(ch * 0.2) + 1)
    cx1, cx2 = int(cw * 0.2), max(int(cw * 0.8), int(cw * 0.2) + 1)
    center = crop[cy1:cy2, cx1:cx2]
    if center.size == 0:
        center = crop

    hsv = cv2.cvtColor(center, cv2.COLOR_BGR2HSV)
    mean_s = float(np.mean(hsv[:, :, 1]))
    mean_v = float(np.mean(hsv[:, :, 2]))

    if mean_s < 42:
        if mean_v < 55:
            return "black"
        if mean_v > 185:
            return "white"
        return "silver"

    # OpenCV Hue range is 0..179
    hue_vals = hsv[:, :, 0][hsv[:, :, 1] >= 45]
    if hue_vals.size == 0:
        return "unknown"
    med_h = float(np.median(hue_vals))
    if med_h < 10 or med_h >= 165:
        return "red"
    if 10 <= med_h < 25:
        return "orange"
    if 25 <= med_h < 38:
        return "yellow"
    if 38 <= med_h < 85:
        return "green"
    if 85 <= med_h < 135:
        return "blue"
    return "unknown"


@dataclass
class DetectionResult:
    """Single object detection output with explicit provenance and optional model confidence."""

    label: str
    category: str
    color_hint: str
    confidence: Optional[float]
    bbox: Tuple[int, int, int, int]
    detector_model: str
    is_simulated: bool

    def to_dict(self, timestamp: str, zone_name: str = "Unknown") -> Dict[str, Any]:
        return {
            "label": self.label,
            "category": self.category,
            "color_hint": self.color_hint,
            "confidence": self.confidence,
            "bbox": list(self.bbox),
            "detector_model": self.detector_model,
            "is_simulated": self.is_simulated,
            "timestamp": timestamp,
            "zone_name": zone_name,
        }


class ObjectDetectorService:
    """CPU-compatible object detector wrapping Ultralytics YOLO with honest fallback."""

    def __init__(
        self,
        backend: str = "auto",
        yolo_model_name: str = "yolov8n.pt",
        confidence_threshold: float = 0.35,
    ) -> None:
        self.backend = backend
        self.yolo_model_name = yolo_model_name
        self.confidence_threshold = confidence_threshold
        self._yolo_model = None
        self._yolo_status: str = "not_initialized"

    def _try_load_yolo(self) -> bool:
        if self._yolo_model is not None:
            return True
        if self.backend == "simulated":
            self._yolo_status = "disabled_by_mode"
            return False
        try:
            from ultralytics import YOLO

            model_path = Path(self.yolo_model_name)
            # Only auto-load if weights exist locally or user explicitly selected yolo backend
            if not model_path.exists() and self.backend == "auto":
                self._yolo_status = f"weights_not_cached ({self.yolo_model_name})"
                return False
            self._yolo_model = YOLO(self.yolo_model_name)
            self._yolo_status = f"loaded ({self.yolo_model_name})"
            return True
        except Exception as exc:
            self._yolo_status = f"unavailable ({exc})"
            logger.warning("YOLO model unavailable: %s", exc)
            return False

    @property
    def status_summary(self) -> str:
        if self._yolo_model is not None:
            return f"YOLO Active ({self.yolo_model_name})"
        return f"Simulated / Heuristic Mode ({self._yolo_status})"

    def detect_frame(
        self,
        image_path: str | Path,
        fixture_objects: Optional[Sequence[Dict[str, Any]]] = None,
        prefer_yolo: bool = True,
    ) -> Tuple[List[DetectionResult], str]:
        """Run object detection on an image frame.

        - When YOLO is loaded and `prefer_yolo` is True, runs real Ultralytics YOLO inference.
        - For labeled synthetic demo fixtures (`fixture_objects` provided) when YOLO is not used
          or yields no detections on synthetic cartoons, returns explicitly labeled simulated
          fixture detections with `is_simulated=True` and `confidence=None`.
        """
        img = cv2.imread(str(image_path))
        if img is None:
            return [], "image_read_error"

        if prefer_yolo and self._try_load_yolo():
            try:
                results = self._yolo_model.predict(
                    source=img,
                    conf=self.confidence_threshold,
                    device="cpu",
                    verbose=False,
                )
                detections: List[DetectionResult] = []
                for res in results:
                    names = res.names or {}
                    if res.boxes is None:
                        continue
                    for box in res.boxes:
                        cls_id = int(box.cls[0].item())
                        conf = round(float(box.conf[0].item()), 4)
                        x1, y1, x2, y2 = [int(v) for v in box.xyxy[0].tolist()]
                        label = str(names.get(cls_id, f"class_{cls_id}")).lower()
                        category = map_label_to_category(label)
                        color = estimate_dominant_color(img, (x1, y1, x2, y2)) if category == "vehicle" else "unknown"
                        detections.append(
                            DetectionResult(
                                label=label,
                                category=category,
                                color_hint=color,
                                confidence=conf,
                                bbox=(x1, y1, x2, y2),
                                detector_model=self.yolo_model_name,
                                is_simulated=False,
                            )
                        )
                if detections or not fixture_objects:
                    return detections, self.yolo_model_name
            except Exception as exc:
                logger.warning("YOLO inference error on %s: %s", image_path, exc)

        if fixture_objects:
            sim_detections: List[DetectionResult] = []
            for obj in fixture_objects:
                bbox = tuple(int(v) for v in obj["bbox"])
                color = estimate_dominant_color(img, bbox) if obj.get("category") == "vehicle" else obj.get("color_hint", "unknown")
                sim_detections.append(
                    DetectionResult(
                        label=str(obj["label"]),
                        category=str(obj["category"]),
                        color_hint=color,
                        confidence=None,
                        bbox=bbox,  # type: ignore[arg-type]
                        detector_model="simulated_scene_fixture",
                        is_simulated=True,
                    )
                )
            return sim_detections, "simulated_scene_fixture"

        return [], self._yolo_status


def render_annotated_frame(
    image_path: str | Path,
    detections: Sequence[Dict[str, Any]],
    output_path: str | Path,
) -> str:
    """Draw bounding boxes and labels onto a copy of the frame and return the saved path."""
    img = cv2.imread(str(image_path))
    if img is None:
        return ""

    out = img.copy()
    for det in detections:
        if "bbox" in det:
            x1, y1, x2, y2 = [int(v) for v in det["bbox"]]
        else:
            x1, y1, x2, y2 = int(det["bbox_x1"]), int(det["bbox_y1"]), int(det["bbox_x2"]), int(det["bbox_y2"])

        cat = str(det.get("category", "other")).lower()
        if cat == "person":
            box_color = (68, 68, 239)   # Refined red (BGR)
        elif cat == "vehicle":
            box_color = (246, 130, 59)  # Electric blue (BGR)
        else:
            box_color = (212, 182, 6)   # Cyan (BGR)

        cv2.rectangle(out, (x1, y1), (x2, y2), box_color, 2)

        label = str(det.get("label", "object"))
        color_hint = str(det.get("color_hint", "unknown"))
        conf = det.get("confidence")
        parts = [label.upper()]
        if color_hint and color_hint != "unknown":
            parts.insert(0, color_hint.upper())
        tag = " ".join(parts)
        if conf is not None:
            tag += f" {float(conf):.2f}"
        elif det.get("is_simulated"):
            tag += " [SIM]"

        (tw, th), _ = cv2.getTextSize(tag, cv2.FONT_HERSHEY_SIMPLEX, 0.45, 1)
        ty = max(th + 8, y1 - 4)
        cv2.rectangle(out, (x1, ty - th - 6), (x1 + tw + 8, ty + 2), box_color, -1)
        cv2.putText(out, tag, (x1 + 4, ty - 3), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 255, 255), 1, cv2.LINE_AA)

    out_file = Path(output_path)
    out_file.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(out_file), out, [int(cv2.IMWRITE_JPEG_QUALITY), 92])
    return str(out_file)
