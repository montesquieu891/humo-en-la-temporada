"""E7: production MCD64A1 reader on every reference fire 2012-2022 (perimeter geometry). Resumable, 4 workers."""
import json, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
R = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(R), str(R.parents[1])]
import pandas as pd, shapely
from humo_platform.validation.mcd64a1 import verify_event_mcd64a1
from lab.data import DATA, perimeters
p = perimeters().to_crs(4326); out = DATA / "e7"; out.mkdir(exist_ok=True)
def run(r):
    f = out / f"{r.fire_id}.json"
    if f.exists(): return
    try: v = verify_event_mcd64a1(r.fire_id, shapely.simplify(r.geometry, 0.0003), r.geometry.centroid.y, (r.t0 + pd.Timedelta(days=7)).to_pydatetime(), (r.t1 - pd.Timedelta(days=8)).to_pydatetime())
    except Exception as x: v = {"status": "exception", "error": repr(x)[:200]}
    f.write_text(json.dumps(v | {"area_ha": r.area_ha, "complex_id": int(r.complex_id)}, default=str)); print(r.fire_id, round(r.area_ha), v["status"], v.get("mcd64a1_burned_ha"), flush=True)
with ThreadPoolExecutor(4) as ex: list(ex.map(run, list(p.itertuples())))
