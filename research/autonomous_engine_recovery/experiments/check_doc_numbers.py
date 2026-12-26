"""Recompute the figures quoted in the documents from results/*.json and check that each one appears in the text."""
import json, sys
from pathlib import Path
R = Path(__file__).resolve().parents[1]; J = lambda n: json.loads((R / "results" / f"{n}.json").read_text()); D = {p.name: p.read_text(encoding="utf-8") for p in R.glob("*.md")}
e1, e2, e3, e4, e5, e6, e7, dg, rp, po = map(J, ("e1_detectability", "e2_test", "e3_recurrence", "e4_signal_meaning", "e5_area", "e6_s2_specificity", "e7_mcd64a1", "diag", "replay", "posthoc_online_power"))
c = lambda v, n=3: f"{v:.{n}f}".replace(".", ","); kn = lambda o, s="/": f"{o.get('k', o.get('hit'))}{s}{o['n']}"
T = []; add = lambda doc, *xs: T.extend((doc, x) for x in xs)
for k, o in e1["argentina_snpp"].items(): add("EXPERIMENT_RESULTS.md", kn(o)); add("DATA_SOURCE_ASSESSMENT.md", *([kn(o)] if k != "all" else []))
for k in ("10-25", "25-100", "100-1000", ">=1000"):
    add("EXPERIMENT_RESULTS.md", kn(e1["chile_snpp"][k]), kn(e7["by_size"][k])); add("DATA_SOURCE_ASSESSMENT.md", kn(e1["argentina_modis"][k]), kn(e1["argentina_snpp_or_modis"][k]), kn(e7["by_size"][k]))
for a in ("A0_production", "A1_components", "A2_stdbscan", "A3_hdbscan", "A4_tracker", "A5_growing"):
    add("ALGORITHM_COMPARISON.md", c(e2["DEV"][a]["f1"]), c(e2["TEST"][a]["f1"]), c(abs(e2["TEST"][a]["diff_vs_A0"])) if a != "A0_production" else "0,924")
for m, o in e4["test"].items(): add("ALGORITHM_COMPARISON.md", c(o["auc"]), c(o["ap"]), c(o["brier"], 4))
for s in ("argentina_DEV", "argentina_TEST"):
    for o in e4["freq_by_n"][s].values(): add("EXPERIMENT_RESULTS.md", kn(o))
for k in ("probable_wildfire", "suspected_wildfire", "thermal_detection"): add("EXPERIMENT_RESULTS.md", kn(e4["freq_by_tier_TEST"][k]))
for o in rp["prototype_TEST"].values(): add("EXPERIMENT_RESULTS.md", f"{o['ref_fires']}/{o['n']}")
for h in ("12h", "24h", "72h", "final"): add("EXPERIMENT_RESULTS.md", po["online"][h]["ref_events_reached"].split("/")[0])
add("EXPERIMENT_RESULTS.md", kn(e3["other_events_flagged"]["DEV"], " / "), kn(e3["other_events_flagged"]["TEST"], " / "), f"{e6['fire']['scar_over_all']['k']} (83 %)", f"mediana {c(e6['s2_over_reference_area_p10_50_90']['v'][1], 2)}", f"mediana {c(e7['ratio_ge_100ha'][1], 2)}")
L, C = dg["bariloche_landfill_2km"], dg["cordon_caulle_vent_4km"]; add("FINAL_RECOMMENDATION.md", f"{L['labelled_probable_or_suspected']} de {L['events']}", f"{C['labelled_probable_or_suspected']} de {C['events']}")
if (R / "results" / "e8_unreferenced.json").exists(): e8 = J("e8_unreferenced"); add("EXPERIMENT_RESULTS.md", f"{e8['scar']['k']} de {e8['sample']}")
bad = [t for t in T if t[1] not in D[t[0]]]; left = [n for n, s in D.items() if "@@" in s]
print(len(T), "figures checked;", len(bad), "missing", bad, "placeholders:", left); sys.exit(bool(bad or left))
