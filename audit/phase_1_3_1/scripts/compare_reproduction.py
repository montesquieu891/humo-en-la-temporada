"""Read-only comparison: catalogue v1.1.1 vs v1.3.1, and event status v1.3.0 vs v1.3.1 (fresh and upgraded databases).

Set HUMO_PG_BASE to e.g. postgresql+psycopg://user:password@localhost:5433 (credentials are never stored in the repo).
"""
import json, os, warnings
import geopandas as gpd, pandas as pd
from sqlalchemy import create_engine
from _catalog import OUT, ROOT
warnings.filterwarnings("ignore")
Q = "select event_id, lifecycle_status, external_confirmation_status st, evidence_tier tier, detection_count, uncertainty_flags_json flags from fire_events order by event_id"
db = lambda n: pd.read_sql(Q, create_engine(f"{os.environ['HUMO_PG_BASE']}/{n}")).set_index("event_id")
a, b = (gpd.read_parquet(ROOT / f"derived/{v}/fire_events.parquet").set_index("event_id").sort_index() for v in ("v1.1.1", "v1.3.1"))
cols = [c for c in ("centroid_lat", "centroid_lon", "detection_count", "overpass_count", "frp_max_mw", "thermal_envelope_km2", "evidence_tier", "lifecycle_status", "first_seen_utc", "last_seen_utc") if c in a]
la, lb = (pd.read_parquet(ROOT / f"derived/{v}/event_detection_links.parquet")[["detection_uid", "current_event_id"]].sort_values("detection_uid").reset_index(drop=True) for v in ("v1.1.1", "v1.3.1"))
rep = {"catalogue_v1_1_1_vs_v1_3_1": {"events": [len(a), len(b)], "same_ids": a.index.equals(b.index), "columns_equal": {c: bool(a[c].equals(b[c])) for c in cols},
       "geometry_equal": bool(a.geometry.geom_equals(b.geometry).all()), "detection_links_equal": bool(la.equals(lb))}}
o, n, u = db("humo_v1_3_0"), db("humo_v1_3_1"), db("humo_v1_3_1_upgrade")
c = o.lifecycle_status != "merged"
rep["status_v1_3_0"] = o[c].st.value_counts().to_dict(); rep["status_v1_3_1"] = n[c].st.value_counts().to_dict()
rep["tier_v1_3_0"] = o[c].tier.value_counts().to_dict(); rep["tier_v1_3_1"] = n[c].tier.value_counts().to_dict()
rep["transitions"] = {f"{x} -> {y}": int(k) for (x, y), k in pd.concat([o[c].st.rename('o'), n[c].st.rename('n')], axis=1).value_counts().items()}
rep["upgrade_equals_fresh"] = {k: bool((n[k] == u[k]).all()) for k in ("st", "tier", "detection_count", "flags")}
fs = lambda x: x["flags"].map(lambda v: set(json.loads(v or "[]")))
rep["upgrade_flag_differences"] = {f: int(k) for f, k in pd.Series([f for i, j in zip(fs(n), fs(u)) for f in i ^ j], dtype=object).value_counts().items()}
json.dump(rep, open("audit/phase_1_3_1/outputs/reproduction_comparison.json", "w"), indent=1)
t = pd.concat([o[c].st.rename("status_v1_3_0"), o[c].tier.rename("tier_v1_3_0"), n[c].st.rename("status_v1_3_1"), n[c].tier.rename("tier_v1_3_1"), n[c]["flags"].rename("flags_v1_3_1")], axis=1)
t.to_csv(OUT / "catalog_status_v1_3_0_vs_v1_3_1.csv")
print(json.dumps(rep, indent=1))
