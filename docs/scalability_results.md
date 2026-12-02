# Scalability Results — AeroGuard Intelligence

**Benchmark Script:** [tests/benchmark_scalability.py](../tests/benchmark_scalability.py)  
**Raw Measured Output:** [data/processed/scalability_benchmark.json](../data/processed/scalability_benchmark.json)  
**Environment:** Windows, Python 3.14.3, SQLite (WAL mode, indexed timestamps/sessions/categories), `psutil` RSS measurement.

---

## Measured Benchmark Table

| Frame Count | Payload Prep (s) | SQLite Bulk Insert (s) | Indexed Search Query (s) | Search Hits | Process RSS (MB) | RSS Delta (MB) | Insert Throughput (frames/s) |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 100 | 0.0005 | 0.0091 | 0.00452 | 41 | 25.11 | 0.61 | 10,989.0 |
| 500 | 0.0022 | 0.0125 | 0.00530 | 61 | 25.70 | 0.53 | 40,000.0 |
| 1,000 | 0.0066 | 0.0157 | 0.00546 | 61 | 26.14 | 0.72 | 63,694.3 |
| 5,000 | 0.0223 | 0.0428 | 0.00815 | 62 | 28.68 | 3.15 | 116,822.4 |

---

## Observations

1. **Sub-10ms Search Latency at 5,000 Frames**: Indexed timestamp + session filtering via `idx_frames_session` and `idx_frames_timestamp` completed in **8.15 ms** at 5,000 indexed frames.
2. **Transactional Bulk Insertion**: Wrapping batch inserts inside a single SQLite WAL transaction achieved **42.8 ms** total insertion time for 5,000 frame records (**116,822.4 frames/sec**).
3. **Low Memory Footprint**: Process RSS grew by only **3.15 MB** when preparing and indexing 5,000 frame metadata records.
4. **Scope Note**: This benchmark isolates metadata preparation, SQLite indexing, and search retrieval latency; per-frame computer vision (YOLO/BLIP) inference time scales linearly with frame count and model choice and is measured separately per frame in `frames.processing_ms`.
