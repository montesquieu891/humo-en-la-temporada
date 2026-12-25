"""Write original_sample (unchanged ids) and draw prospective_validation_sample (protocol section 6)."""
import json
import pandas as pd
from _catalog import OUT, events
from humo_platform.validation.sampling import SAMPLE_SEED, assign_sites, draw_prospective_sample

OUT.mkdir(parents=True, exist_ok=True)
ev = events().reset_index(drop=True)
for km in (2, 5, 10):
    ev[f"site_{km}km"] = assign_sites(ev.centroid_lat.tolist(), ev.centroid_lon.tolist(), km)
cols = ["event_id", "evidence_tier", "detection_count", "overpass_count", "frp_max_mw", "thermal_envelope_km2", "nearest_locality_name",
        "nearest_locality_km", "centroid_lat", "centroid_lon", "first_seen_utc", "last_seen_utc", "site_2km", "site_5km", "site_10km"]
old = json.load(open("data/platform/validation/v1_3/benchmark_sample.json", encoding="utf-8"))
o = pd.DataFrame(old)[["event_id", "stratum"]].rename(columns={"stratum": "phase_1_3_stratum"}).merge(ev[cols], on="event_id", validate="1:1")
frame = ev[~ev.event_id.isin(o.event_id)]
p = draw_prospective_sample(frame[cols])
assert len(o) == 38 and len(p) == 40 and not set(o.event_id) & set(p.event_id)
for name, d, meta in (("original_sample", o, {"design": "hand-picked list of Phase 1.3, non-probabilistic, unchanged"}),
                      ("prospective_validation_sample", p, {"design": "stratified SRS without replacement", "seed": SAMPLE_SEED, "frame_size": len(frame),
                       "reserved_for_second_audit": sorted(set(frame.event_id) - set(p.event_id))})):
    f = OUT / f"{name}.json"
    if f.exists():
        raise SystemExit(f"{f} exists: samples are drawn once")
    d = d.assign(**{c: d[c].map(lambda t: t.isoformat()) for c in ("first_seen_utc", "last_seen_utc")})
    f.write_text(json.dumps({"name": name, "n": len(d), "sites_5km": int(d.site_5km.nunique()), **meta, "events": d.to_dict("records")}, indent=1, ensure_ascii=False), encoding="utf-8")
    print(name, len(d), "sites", d.site_2km.nunique(), d.site_5km.nunique(), d.site_10km.nunique())
print(p.groupby("stratum").agg(n=("event_id", "size"), pi=("inclusion_probability", "first")))
ev[cols].assign(sample=ev.event_id.map(lambda e: "original" if e in set(o.event_id) else "prospective" if e in set(p.event_id) else "reserved")).to_csv(OUT / "catalog_142_with_sites.csv", index=False)
