"""Video processing and simulated surveillance scene generation."""

from src.video.processor import ExtractedFrame, VideoProcessingError, extract_frames_from_video
from src.video.sample_generator import (
    DEMO_SCENARIOS,
    DemoFrameFixture,
    generate_demo_scenario_frames,
    generate_sample_video_and_csv,
)

__all__ = [
    "DEMO_SCENARIOS",
    "DemoFrameFixture",
    "ExtractedFrame",
    "VideoProcessingError",
    "extract_frames_from_video",
    "generate_demo_scenario_frames",
    "generate_sample_video_and_csv",
]
