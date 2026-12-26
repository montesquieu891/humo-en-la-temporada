"""E6: production Sentinel-2 scar test on real fires (2019-2022) and on the SAME envelopes one year earlier. Resumable, 6 workers."""
import json, sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
R = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(R), str(R.parents[1])]
import pandas as pd, shapely.wkt
from humo_platform.validation.s2_dnbr import verify_event_s2_dnbr
from lab.data import AOI, DATA, firms, perimeters
from lab.events import argentina
from lab.guard import assert_dev
e = argentina(); e = e[e.in_area & e.ref & (e.t0 >= pd.Timestamp("2018-12-15", tz="UTC"))]
E = pd.read_parquet(DATA / "cache" / "a0_events.parquet").set_index("event_id"); d = firms("viirs-snpp", AOI)
det = d[["longitude", "latitude"]].assign(acq_datetime_utc=d.t, event_id=pd.read_parquet(DATA / "cache" / "a0_links.parquet").event_id.to_numpy())
per = perimeters().to_crs(4326); out = DATA / "e6"; out.mkdir(exist_ok=True); jobs = []
for i, r in e.iterrows():
    g = shapely.wkt.loads(E.thermal_envelope_wkt[i]); jobs.append((i, "fire", g, r, r.t0, r.t1))
    a, b = r.t0 - pd.DateOffset(years=1), r.t1 - pd.DateOffset(years=1)
    clash = ((per.t0 <= b + pd.Timedelta(days=45)) & (per.t1 >= a - pd.Timedelta(days=45)) & per.intersects(g)).any()
    if not clash: jobs.append((i, "control_minus_1y", g, r, a, b))
def run(j):
    i, kind, g, r, a, b = j; f = out / f"{i}__{kind}.json"
    if f.exists(): return
    assert_dev([b + pd.Timedelta(days=45)], "s2 window")
    try: v = verify_event_s2_dnbr(i, g, float(r.lat), float(r.lon), a.to_pydatetime(), b.to_pydatetime(), det)
    except Exception as x: v = {"status": "exception", "error": repr(x)[:200]}
    f.write_text(json.dumps(v | {"kind": kind, "n_det": int(r.n), "complex_id": float(r.complex_id)}, default=str)); print(i, kind, v["status"], v.get("s2_burned_area_ha"), flush=True)
print(len(jobs), "jobs", flush=True)
with ThreadPoolExecutor(6) as ex: list(ex.map(run, jobs))
