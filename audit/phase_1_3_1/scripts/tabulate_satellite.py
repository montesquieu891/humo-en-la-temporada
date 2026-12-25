"""One row per event: corrected S2, MCD64A1 and, for the 38 originals, the Phase 1.3 result."""
import json
import pandas as pd
from _catalog import OUT

cat = pd.read_csv(OUT / "catalog_142_with_sites.csv")
cat = cat[cat["sample"] != "reserved"]
old = json.load(open("data/platform/validation/v1_3/s2_dnbr_evidence.json", encoding="utf-8"))
old = {k: v for k, v in (old.items() if isinstance(old, dict) else [(x.get("event_id"), x) for x in old])}
rows = []
for e in cat.itertuples():
    p = OUT / f"satellite/{e.event_id}.json"
    if not p.exists():
        continue
    d = json.load(open(p, encoding="utf-8")); s, m, o = d["s2"], d["mcd64a1"], old.get(e.event_id) or {}
    se = s.get("sensitivity") or {}
    ha = [v.get("s2_burned_area_ha") for v in se.values() if isinstance(v, dict) and v.get("s2_burned_area_ha") is not None]
    rows.append(dict(event_id=e.event_id, sample=e.sample, tier=e.evidence_tier, n_det=e.detection_count, site=e.site_5km,
        s2_v13=o.get("status"), s2_ha_v13=o.get("s2_burned_area_ha", o.get("burned_area_ha")), s2_v131=s["status"], s2_ha_v131=s.get("s2_burned_area_ha"),
        s2_frac=s.get("scar_fraction_envelope", s.get("scar_fraction")), dnbr_min=s.get("dnbr_min"), dnbr_max=s.get("dnbr_max"), share_gt2=s.get("share_abs_dnbr_gt_2"),
        placebo_n=s.get("placebo_n"), placebo_p=s.get("placebo_p"), sens_min=min(ha) if ha else None, sens_max=max(ha) if ha else None,
        sens_status=";".join(sorted({v.get("status", "?") for v in se.values() if isinstance(v, dict)})), flags=";".join(s.get("flags") or []),
        mcd=m["status"], mcd_ha=m.get("mcd64a1_burned_ha")))
t = pd.DataFrame(rows)
t.to_csv(OUT / "satellite_results.csv", index=False)
if __name__ == "__main__":
    pd.set_option("display.width", 260); pd.set_option("display.max_columns", 40); pd.set_option("display.max_rows", 100)
    t["event_id"] = t.event_id.str[4:23]
    print(t.drop(columns=["sens_status", "flags", "tier"]).to_string(index=False))
    print(pd.crosstab(t["sample"], t.s2_v131)); print(pd.crosstab(t["sample"], t.mcd)); print(t.groupby("flags").size())
