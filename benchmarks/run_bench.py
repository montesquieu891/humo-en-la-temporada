"""Benchmark associator_reference.py vs optimized associator.py on synthetic datasets."""
from __future__ import annotations

import json
import time
import tracemalloc
from pathlib import Path

from benchmarks.associator_reference import associate_detections as ref_associate
from benchmarks.equivalence import digest, light
from benchmarks.synthetic import firms_frame
from humo_platform.engine.associator import associate_detections as opt_associate
from humo_platform.ingestion.normalizer import normalize_firms_dataframe


def _bench_one(fn, dets, ref_now) -> tuple[float, int, str, int, int]:
    tracemalloc.start()
    t0 = time.perf_counter()
    out = fn(dets, reference_now_utc=ref_now)
    elapsed = time.perf_counter() - t0
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    return elapsed, peak, digest(out), len(out.events), len(out.merges)


def main() -> None:
    results = []
    for n in (5_000, 20_000):
        df = firms_frame(n, mode="archive")
        recs = normalize_firms_dataframe(
            df, run_id=f"bench-{n}", raw_file_or_url="synthetic.csv", source_product="VIIRS_SNPP_SP"
        )
        dets = light(recs)
        ref_now = max(d.acq_datetime_utc for d in dets)

        ref_t, ref_mem, ref_sha, ref_ev, ref_m = _bench_one(ref_associate, dets, ref_now)
        opt_t, opt_mem, opt_sha, opt_ev, opt_m = _bench_one(opt_associate, dets, ref_now)

        assert ref_sha == opt_sha, f"SHA-256 mismatch at n={n}: {ref_sha} != {opt_sha}"
        results.append(
            {
                "detections": n,
                "mode": "archive",
                "reference_wall_s": round(ref_t, 4),
                "optimized_wall_s": round(opt_t, 4),
                "speedup": round(ref_t / opt_t, 2) if opt_t > 0 else None,
                "reference_peak_mb": round(ref_mem / (1024 * 1024), 2),
                "optimized_peak_mb": round(opt_mem / (1024 * 1024), 2),
                "sha256": opt_sha,
                "sha256_match": True,
                "events": opt_ev,
                "merges": opt_m,
            }
        )

    out_path = Path(__file__).resolve().parent / "results_associator.json"
    out_path.write_text(json.dumps({"benchmarks": results}, indent=2), encoding="utf-8")
    print(json.dumps({"benchmarks": results}, indent=2))


if __name__ == "__main__":
    main()
