"""v1.3.2 against the stored v1.3.1 run on 2012-2022 data: same groups and tiers, only new annotations. No reserved events."""
import json, sys
from pathlib import Path
R = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(R), str(R.parents[1])]
import pandas as pd
from humo_platform import __version__
from humo_platform.engine.associator import associate_detections
from humo_platform.ingestion.normalizer import normalize_firms_dataframe
from lab.data import AOI, DATA, RESULTS, firms
from lab.events import argentina
NEW = {"recurrent_heat_site_requires_verification", "proximity_to_known_emission_point_requires_verification"}
d = firms("viirs-snpp", AOI); out = associate_detections(normalize_firms_dataframe(d.drop(columns=["t", "x", "y", "day"]), "lab", "firms-archive", source_product="VIIRS_SNPP_SP"))
n = pd.DataFrame([e.model_dump() for e in out.events]).set_index("event_id"); o = pd.read_parquet(DATA / "cache" / "a0_events.parquet").set_index("event_id")
strip = lambda s: [f for f in json.loads(s) if f not in NEW]
drop = lambda s: {k: v for k, v in json.loads(s).items() if k not in {"site_history", "known_emission_point"}}
skip = {"engine_version", "updated_at_utc", "uncertainty_flags_json", "classification_rationale_json"}
same = {c: bool((n[c].astype(str) == o[c].astype(str)).all()) for c in o.columns if c not in skip} if n.index.equals(o.index) else {"event_ids": False}
same["flags_minus_new"] = [strip(x) for x in n.uncertainty_flags_json] == [strip(x) for x in o.uncertainty_flags_json]; same["rationale_minus_new"] = [drop(x) for x in n.classification_rationale_json] == [drop(x) for x in o.classification_rationale_json]
c = n[n.lifecycle_status.ne("merged")]; h = pd.DataFrame([json.loads(x)["site_history"] for x in c.classification_rationale_json], index=c.index); a = argentina().reindex(c.index); fl = c.uncertainty_flags_json
res = {"version": __version__, "events": len(n), "differing_columns": [k for k, v in same.items() if not v], "history_status": h.status.value_counts().to_dict(),
       "months_equal_to_lab_E3": f"{int((h.distinct_months == a.rec).sum())}/{len(h)}", "flag_disagreements_with_lab_E3": int(((h.distinct_months >= 3) != (a.rec >= 3)).sum()),
       "reference_fire_events_flagged_recurrent": f"{int((h.status.eq('recurrent') & a.ref).sum())}/{int(a.ref.sum())}", "emission_point_flag": int(fl.str.contains("known_emission_point").sum()), "reference_fire_events_flagged_emission_point": int((fl.str.contains("known_emission_point") & a.ref).sum())}
(RESULTS / "v1_3_2_equivalence.json").write_text(json.dumps(res, indent=1)); print(json.dumps(res, indent=1)); sys.exit(bool(res["differing_columns"]))
