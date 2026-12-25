"""Metrics for both samples (protocol section 5) from the evidence bundle and the engine's own policy."""
import json
import pandas as pd
from _catalog import OUT
from humo_platform.engine.evidence_policy import assess_external_evidence
from humo_platform.models.domain import ExternalEvidenceRecord
from humo_platform.validation.metrics import compute_validation_report

by = {}
for r in json.load(open(OUT / "external_evidence_v1_3_1.json", encoding="utf-8"))["records"]:
    by.setdefault(r["event_id"], []).append(ExternalEvidenceRecord.model_validate(r))
out, table = {}, []
for name in ("original_sample", "prospective_validation_sample"):
    rows = []
    for e in json.load(open(OUT / f"{name}.json", encoding="utf-8"))["events"]:
        recs = by[e["event_id"]]
        doc = assess_external_evidence([r for r in recs if r.evidence_domain == "documentary"])
        full = assess_external_evidence(recs)
        label = {"externally_confirmed": "fire", "externally_refuted": "non_fire", "conflicting": "conflicting"}.get(doc.status, "unverified")
        obs = {r.evidence_type: r for r in recs if r.evidence_domain == "satellite"}
        rows.append({**e, "documentary_label": label, "documentary_level": doc.support_level, "s2_status": obs["sentinel2_dnbr"].observation_status, "mcd_status": obs["modis_mcd64a1"].observation_status,
                     "s2_burned_area_ha": obs["sentinel2_dnbr"].s2_burned_area_ha, "resulting_status": full.status, "balance": full.balance})
    out[name] = compute_validation_report(rows, name, weighted=name.startswith("prospective"))
    table += [{"sample": name, **r} for r in rows]
json.dump(out, open(OUT / "validation_metrics_v1_3_1.json", "w", encoding="utf-8"), indent=1, ensure_ascii=False)
t = pd.DataFrame(table); t.to_csv(OUT / "event_results_v1_3_1.csv", index=False)
print(t.groupby("sample").resulting_status.value_counts())
for n, r in out.items():
    print("==", n, r["sites"], r["status_counts"], r["s2_vs_mcd64a1"])
    for k, v in r["coverage"].items(): print("  cov", k, v)
    print("  corrob", r["satellite_corroboration_overall"]["satellite_corroboration"]); print("  s2", r["satellite_corroboration_overall"]["sentinel2_corroboration"])
    print("  sens", {k: v["ci_95_site"] for k, v in r["satellite_corroboration_site_sensitivity"].items()})
    print("  prec", r["documentary_precision_probable_plus_suspected"])
    for g in ("by_thermal_class", "by_locality_distance", "by_season"):
        for k, v in r[g].items(): x = v["satellite_corroboration"]; print("  ", g, k, x["k"], x["n"], x["estimate"], x.get("ci_95_site"), v["sites"], v["documentary_labels"])
    for k, v in r["exploratory_hypotheses"].items():
        if k != "note": x = v["satellite_corroboration"]; print("  ", k, v["events"], v["sites"], x["k"], x["n"], v["documentary_labels"])
