"""OpenCV video frame extraction and metadata validation."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

import cv2
import numpy as np

from src.telemetry.simulator import format_iso, parse_timestamp
from src.utilities.logger import get_logger

logger = get_logger(__name__)


class VideoProcessingError(RuntimeError):
    """Raised when a video file is missing, unreadable, or invalid."""


@dataclass
class ExtractedFrame:
    """Represents a sampled video frame saved to disk."""

    frame_index: int
    timestamp: str
    image_path: str
    width: int
    height: int
    checksum: str


def compute_image_checksum(image_bgr: np.ndarray) -> str:
    """Compute a deterministic SHA-256 digest of raw image bytes for duplicate prevention."""
    return hashlib.sha256(image_bgr.tobytes()).hexdigest()


def probe_video_metadata(video_path: str | Path) -> Dict[str, float | int]:
    """Read FPS, frame count, dimensions, and duration from a video file."""
    path = Path(video_path)
    if not path.exists() or not path.is_file():
        raise VideoProcessingError(f"Video file does not exist: {path}")

    cap = cv2.VideoCapture(str(path))
    if not cap.isOpened():
        raise VideoProcessingError(f"Unable to open video file with OpenCV: {path}")
    try:
        fps = float(cap.get(cv2.CAP_PROP_FPS) or 0.0)
        if fps <= 0.0:
            fps = 1.0
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
        duration_sec = (total_frames / fps) if total_frames > 0 else 0.0
        return {
            "fps": round(fps, 2),
            "total_frames": total_frames,
            "width": width,
            "height": height,
            "duration_sec": round(duration_sec, 2),
        }
    finally:
        cap.release()


def extract_frames_from_video(
    video_path: str | Path,
    output_dir: str | Path,
    sampling_interval_sec: float = 1.0,
    start_timestamp: Optional[str] = None,
    max_frames: int = 120,
    prefix: str = "vid",
    progress_callback: Optional[Callable[[float, str], None]] = None,
) -> Tuple[List[ExtractedFrame], Dict[str, float | int]]:
    """Extract frames from a video file at the requested sampling interval."""
    path = Path(video_path)
    meta = probe_video_metadata(path)

    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    base_dt = parse_timestamp(start_timestamp) if start_timestamp else None
    if base_dt is None:
        base_dt = datetime.now(timezone.utc).replace(microsecond=0)

    cap = cv2.VideoCapture(str(path))
    if not cap.isOpened():
        raise VideoProcessingError(f"Failed to reopen video file: {path}")

    fps = float(meta["fps"]) if meta["fps"] > 0 else 1.0
    frame_step = max(1, int(round(fps * max(0.2, sampling_interval_sec))))
    total_frames = max(1, int(meta["total_frames"]))

    extracted: List[ExtractedFrame] = []
    frame_idx = 0
    try:
        while len(extracted) < max_frames:
            ret, frame = cap.read()
            if not ret:
                break
            if frame_idx % frame_step == 0:
                offset_sec = frame_idx / fps
                ts_str = format_iso(base_dt + timedelta(seconds=offset_sec))
                img_filename = f"{prefix}_frame_{frame_idx:05d}.jpg"
                img_path = out_dir / img_filename
                cv2.imwrite(str(img_path), frame, [int(cv2.IMWRITE_JPEG_QUALITY), 92])
                checksum = compute_image_checksum(frame)
                h, w = frame.shape[:2]
                extracted.append(
                    ExtractedFrame(
                        frame_index=frame_idx,
                        timestamp=ts_str,
                        image_path=str(img_path),
                        width=w,
                        height=h,
                        checksum=checksum,
                    )
                )
                if progress_callback:
                    pct = min(1.0, frame_idx / total_frames)
                    progress_callback(pct, f"Extracted frame {frame_idx} ({ts_str})")
            frame_idx += 1
    finally:
        cap.release()

    if not extracted:
        raise VideoProcessingError(f"No readable frames could be extracted from {path.name}.")

    if progress_callback:
        progress_callback(1.0, f"Extracted {len(extracted)} sampled frames from {path.name}.")
    return extracted, meta
