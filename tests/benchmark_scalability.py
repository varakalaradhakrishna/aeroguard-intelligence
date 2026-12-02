"""Real scalability benchmark measuring processing, SQLite insert, search, and memory."""

from __future__ import annotations

import json
import os
import sys
import tempfile
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import psutil

from src.database import AeroGuardRepository, DatabaseManager


def run_benchmark(counts: tuple[int, ...] = (100, 500, 1000, 5000)) -> list[dict]:
    process = psutil.Process(os.getpid())
    results: list[dict] = []

    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        for n in counts:
            db_file = tmp_path / f"bench_{n}.db"
            db = DatabaseManager(db_file)
            repo = AeroGuardRepository(db)
            session = repo.create_session(name=f"Benchmark {n} frames", mode="simulated")

            mem_before_mb = process.memory_info().rss / (1024 * 1024)

            # 1. Measure payload preparation / synthetic frame record generation
            t_prep_0 = time.perf_counter()
            base_dt = datetime(2026, 12, 2, 0, 0, 0, tzinfo=timezone.utc)
            frames_payload = []
            for i in range(n):
                ts = (base_dt + timedelta(seconds=i)).strftime("%Y-%m-%dT%H:%M:%SZ")
                frames_payload.append(
                    {
                        "frame_uid": f"FRM-B{n}-{i:05d}",
                        "session_id": session["id"],
                        "frame_index": i,
                        "timestamp": ts,
                        "image_path": f"data/processed/frames/bench_{i:05d}.jpg",
                        "width": 640,
                        "height": 360,
                        "checksum": f"chk_{n}_{i:05d}",
                        "processing_ms": 1.2,
                        "zone_name": "Main Gate" if i % 2 == 0 else "Garage Driveway",
                        "is_simulated": True,
                    }
                )
            prep_sec = round(time.perf_counter() - t_prep_0, 4)

            # 2. Measure SQLite bulk insertion time
            t_ins_0 = time.perf_counter()
            inserted = repo.insert_frames_bulk(frames_payload)
            insert_sec = round(time.perf_counter() - t_ins_0, 4)
            assert inserted == n

            # 3. Measure indexed search / retrieval time (timestamp + zone query)
            t_search_0 = time.perf_counter()
            found = repo.list_frames(session_id=session["id"], search_text="00:01", limit=200)
            search_sec = round(time.perf_counter() - t_search_0, 5)

            mem_after_mb = process.memory_info().rss / (1024 * 1024)
            results.append(
                {
                    "frame_count": n,
                    "prep_sec": prep_sec,
                    "db_insert_sec": insert_sec,
                    "search_sec": search_sec,
                    "search_hits": len(found),
                    "rss_memory_mb": round(mem_after_mb, 2),
                    "rss_delta_mb": round(max(0.0, mem_after_mb - mem_before_mb), 2),
                    "throughput_frames_per_sec": round(n / max(insert_sec, 1e-6), 1),
                }
            )
    return results


if __name__ == "__main__":
    project_root = Path(__file__).resolve().parents[1]
    out_json = project_root / "data" / "processed" / "scalability_benchmark.json"
    out_json.parent.mkdir(parents=True, exist_ok=True)
    bench = run_benchmark()
    out_json.write_text(json.dumps(bench, indent=2), encoding="utf-8")
    print(json.dumps(bench, indent=2))
