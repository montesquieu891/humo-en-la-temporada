"""Run the unmodified production associator v1.3.1 on the 2012-2022 history. Output: data/cache/a0_{events,links}.parquet"""
import sys, time
from pathlib import Path
R = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(R), str(R.parents[1])]
import pandas as pd
import humo_platform
assert str(R.parents[1]) in humo_platform.__file__
from humo_platform.engine.associator import associate_detections
from humo_platform.ingestion.normalizer import normalize_firms_dataframe
from lab.data import AOI, DATA, firms

d = firms("viirs-snpp", AOI)
recs = normalize_firms_dataframe(d.drop(columns=["t", "x", "y", "day"]), "lab", "firms-archive", source_product="VIIRS_SNPP_SP")
t = time.time(); out = associate_detections(recs, engine_version="1.3.1"); sec = time.time() - t
uid = {r.detection_uid: i for i, r in enumerate(recs)}
assert len(uid) == len(d)
lk = pd.DataFrame([(uid[l.detection_uid], l.current_event_id, l.initial_event_id) for l in out.links], columns=["i", "event_id", "initial_event_id"]).sort_values("i")
pd.DataFrame([e.model_dump() for e in out.events]).to_parquet(DATA / "cache" / "a0_events.parquet")
lk.to_parquet(DATA / "cache" / "a0_links.parquet")
(DATA / "cache" / "a0_seconds.txt").write_text(f"{sec:.1f}")
print(len(d), len(out.events), len(out.merges), round(sec, 1))
