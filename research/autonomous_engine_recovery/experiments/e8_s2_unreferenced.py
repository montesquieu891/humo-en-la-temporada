"""E8 (added after E6, see EXPERIMENT_DESIGN section 8): scar test on a simple random sample of 40 events WITHOUT a reference fire. Resumable."""
import json, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
R = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(R), str(R.parents[1])]
import pandas as pd, shapely.wkt
from humo_platform.validation.s2_dnbr import verify_event_s2_dnbr
from lab.data import AOI, DATA, SEED, firms
from lab.events import argentina
from lab.guard import assert_dev
e = argentina(); pop = e[e.in_area & ~e.ref & e.split.eq("TEST") & (e.t0 >= pd.Timestamp("2018-12-15", tz="UTC"))].sort_index(); s = pop.sample(40, random_state=SEED)
E = pd.read_parquet(DATA / "cache" / "a0_events.parquet").set_index("event_id"); d = firms("viirs-snpp", AOI)
det = d[["longitude", "latitude"]].assign(acq_datetime_utc=d.t, event_id=pd.read_parquet(DATA / "cache" / "a0_links.parquet").event_id.to_numpy()); out = DATA / "e8"; out.mkdir(exist_ok=True)
print(len(pop), "population", flush=True)
def run(i):
    r = s.loc[i]; f = out / f"{i}.json"
    if f.exists(): return
    assert_dev([r.t1 + pd.Timedelta(days=45)], "s2 window")
    try: v = verify_event_s2_dnbr(i, shapely.wkt.loads(E.thermal_envelope_wkt[i]), float(r.lat), float(r.lon), r.t0.to_pydatetime(), r.t1.to_pydatetime(), det)
    except Exception as x: v = {"status": "exception", "error": repr(x)[:200]}
    f.write_text(json.dumps(v | {"n_det": int(r.n), "rec": int(r.rec), "nonveg": float(r.nonveg), "tier": r.evidence_tier, "population": len(pop)}, default=str)); print(i, int(r.n), int(r.rec), r.evidence_tier, v["status"], v.get("s2_burned_area_ha"), flush=True)
with ThreadPoolExecutor(6) as ex: list(ex.map(run, s.index))
