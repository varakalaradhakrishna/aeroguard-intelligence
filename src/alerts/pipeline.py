"""End-to-end processing pipeline connecting video, telemetry, vision, context, and alerts."""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence

from src.alerts.rule_engine import SecurityRuleEngine
from src.database.repository import AeroGuardRepository
from src.intelligence.context_engine import ContextAnalyzer
from src.telemetry.simulator import associate_telemetry, generate_simulated_telemetry
from src.utilities.config import AppConfig
from src.video.processor import extract_frames_from_video
from src.video.sample_generator import DemoFrameFixture, generate_demo_scenario_frames
from src.vision.captioner import ImageCaptioner
from src.vision.detector import ObjectDetectorService, render_annotated_frame


class MonitoringPipeline:
    """Coordinates frame ingestion, telemetry association, detection, context, and alerting."""

    def __init__(self, repo: AeroGuardRepository, config: AppConfig) -> None:
        self.repo = repo
        self.config = config
        self.detector = ObjectDetectorService(
            backend=config.detector_backend,
            yolo_model_name=config.yolo_model,
            confidence_threshold=config.yolo_confidence,
        )
        self.captioner = ImageCaptioner(
            model_name=config.vlm_model,
            enabled=config.enable_vlm_captioning,
        )
        self.context_analyzer = ContextAnalyzer(repo)
        self.rule_engine = SecurityRuleEngine(repo)

    def _zone_map(self) -> Dict[str, Dict[str, Any]]:
        return {z["zone_name"]: z for z in self.repo.list_zones()}

    def run_demo_scenario(
        self,
        scenario_key: str = "full_assessment_patrol",
        session_name: Optional[str] = None,
        progress_callback: Optional[Callable[[float, str], None]] = None,
    ) -> Dict[str, Any]:
        """Run a complete simulated drone monitoring scenario and persist all evidence."""
        session = self.repo.create_session(
            name=session_name or f"Simulated Patrol ({scenario_key})",
            mode="simulated",
            drone_id=self.config.drone_id,
            status="active",
            notes="Simulated drone surveillance demonstration using synthetic fixtures.",
        )

        frames_out = self.config.frames_dir / f"session_{session['id']}"
        fixtures, sim_telemetry = generate_demo_scenario_frames(
            output_dir=frames_out,
            scenario_key=scenario_key,
            drone_id=self.config.drone_id,
        )

        for t in sim_telemetry:
            t["session_id"] = session["id"]
        self.repo.insert_telemetry_batch(sim_telemetry)
        stored_telemetry = self.repo.get_telemetry_for_session(session["id"])

        summary = self._process_frame_fixtures(
            session_id=session["id"],
            fixtures=fixtures,
            telemetry_records=stored_telemetry,
            annotated_dir=frames_out / "annotated",
            is_simulated=True,
            prefer_yolo=False,
            progress_callback=progress_callback,
        )
        self.repo.update_session_status(session["id"], "completed")
        summary["session"] = self.repo.get_session(session["id"])
        return summary

    def process_video_file(
        self,
        video_path: str | Path,
        session_name: str,
        sampling_interval_sec: Optional[float] = None,
        start_timestamp: Optional[str] = None,
        telemetry_records: Optional[List[Dict[str, Any]]] = None,
        generate_fallback_telemetry: bool = True,
        default_zone: str = "Main Gate",
        max_frames: int = 120,
        is_simulated: bool = False,
        progress_callback: Optional[Callable[[float, str], None]] = None,
    ) -> Dict[str, Any]:
        """Process an uploaded or sample video file with optional telemetry."""
        interval = sampling_interval_sec or self.config.default_sampling_interval
        session = self.repo.create_session(
            name=session_name,
            mode="simulated" if is_simulated else "video_upload",
            drone_id=self.config.drone_id,
            status="active",
        )
        frames_out = self.config.frames_dir / f"session_{session['id']}"
        extracted, meta = extract_frames_from_video(
            video_path=video_path,
            output_dir=frames_out,
            sampling_interval_sec=interval,
            start_timestamp=start_timestamp,
            max_frames=max_frames,
            prefix=f"s{session['id']}",
            progress_callback=progress_callback,
        )

        vid_source = self.repo.register_video_source(
            session_id=session["id"],
            filename=Path(video_path).name,
            filepath=str(video_path),
            source_type="simulated" if is_simulated else "uploaded",
            duration_sec=float(meta["duration_sec"]),
            fps=float(meta["fps"]),
            width=int(meta["width"]),
            height=int(meta["height"]),
            total_frames=int(meta["total_frames"]),
        )

        if telemetry_records:
            for t in telemetry_records:
                t["session_id"] = session["id"]
            self.repo.insert_telemetry_batch(telemetry_records)
        elif generate_fallback_telemetry and extracted:
            from src.telemetry.simulator import parse_timestamp

            first_dt = parse_timestamp(extracted[0].timestamp)
            sim_t = generate_simulated_telemetry(
                session_id=session["id"],
                start_time=first_dt,
                num_points=len(extracted),
                interval_sec=interval,
                drone_id=self.config.drone_id,
                zone_sequence=[default_zone],
            )
            self.repo.insert_telemetry_batch(sim_t)

        stored_telemetry = self.repo.get_telemetry_for_session(session["id"])

        fixtures = [
            DemoFrameFixture(
                frame_index=ef.frame_index,
                timestamp=ef.timestamp,
                zone_name=default_zone,
                image_path=ef.image_path,
                width=ef.width,
                height=ef.height,
                checksum=ef.checksum,
                scenario_note="Extracted video frame",
                expected_objects=[],
            )
            for ef in extracted
        ]

        summary = self._process_frame_fixtures(
            session_id=session["id"],
            fixtures=fixtures,
            telemetry_records=stored_telemetry,
            annotated_dir=frames_out / "annotated",
            video_source_id=vid_source["id"],
            is_simulated=is_simulated,
            prefer_yolo=True,
            progress_callback=progress_callback,
        )
        self.repo.update_session_status(session["id"], "completed")
        summary["session"] = self.repo.get_session(session["id"])
        summary["video_source"] = vid_source
        return summary

    def _process_frame_fixtures(
        self,
        session_id: int,
        fixtures: Sequence[DemoFrameFixture],
        telemetry_records: Sequence[Dict[str, Any]],
        annotated_dir: Path,
        video_source_id: Optional[int] = None,
        is_simulated: bool = True,
        prefer_yolo: bool = True,
        progress_callback: Optional[Callable[[float, str], None]] = None,
    ) -> Dict[str, Any]:
        zone_map = self._zone_map()
        frames_saved = 0
        detections_saved = 0
        events_saved = 0
        alerts_saved: List[Dict[str, Any]] = []
        total = max(1, len(fixtures))

        for idx, fix in enumerate(fixtures):
            t0 = time.perf_counter()
            tel = associate_telemetry(fix.timestamp, telemetry_records, max_delta_sec=30.0)
            effective_zone = fix.zone_name if fix.zone_name != "Unknown" else (tel.get("zone_name", "Unknown") if tel else "Unknown")
            if tel and tel.get("zone_name") and fix.zone_name == "Unknown":
                effective_zone = str(tel["zone_name"])

            det_results, _ = self.detector.detect_frame(
                image_path=fix.image_path,
                fixture_objects=fix.expected_objects,
                prefer_yolo=prefer_yolo,
            )
            caption_text, caption_model = self.captioner.describe_frame(fix.image_path)

            ann_path = ""
            if det_results:
                det_dicts_preview = [d.to_dict(fix.timestamp, effective_zone) for d in det_results]
                ann_file = annotated_dir / f"ann_{Path(fix.image_path).name}"
                ann_path = render_annotated_frame(fix.image_path, det_dicts_preview, ann_file)

            elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            frame_row, created_new = self.repo.insert_frame(
                session_id=session_id,
                video_source_id=video_source_id,
                frame_index=fix.frame_index,
                timestamp=fix.timestamp,
                image_path=fix.image_path,
                annotated_path=ann_path,
                width=fix.width,
                height=fix.height,
                checksum=fix.checksum,
                processing_ms=elapsed_ms,
                ai_caption=caption_text,
                caption_model=caption_model,
                zone_name=effective_zone,
                telemetry_id=tel["id"] if tel else None,
                is_simulated=is_simulated,
            )

            if created_new:
                frames_saved += 1
                det_dicts = [d.to_dict(fix.timestamp, effective_zone) for d in det_results]
                saved_dets = self.repo.insert_detections(frame_row["id"], session_id, det_dicts)
                detections_saved += len(saved_dets)

                event_payload = self.context_analyzer.analyze_frame_context(
                    session_id=session_id,
                    frame=frame_row,
                    detections=saved_dets,
                    telemetry=tel,
                    zone_map=zone_map,
                    restricted_hours=(self.config.restricted_start_hour, self.config.restricted_end_hour),
                )
                saved_event = self.repo.insert_security_event(event_payload)
                events_saved += 1

                new_alerts = self.rule_engine.evaluate(
                    session_id=session_id,
                    frame=frame_row,
                    detections=saved_dets,
                    telemetry=tel,
                    event=saved_event,
                    zone_map=zone_map,
                )
                alerts_saved.extend(new_alerts)

            if progress_callback:
                progress_callback((idx + 1) / total, f"Processed frame {idx + 1}/{total} ({fix.timestamp})")

        return {
            "frames_processed": frames_saved,
            "detections_created": detections_saved,
            "events_created": events_saved,
            "alerts_generated": alerts_saved,
        }
