import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np, pandas as pd, pytest
from lab.cluster import bcubed, growing_radius, links, object_tracker, st_components, st_dbscan
from lab.engine import assess
from lab.guard import ReservedDataError, assert_dev

CFG = {"recurrence": {"min_months": 3}, "signal_model": {"intercept": -3.0, "coef_log10_n": 2.5, "report_threshold": 0.5, "calibration_ref": "t"}}
EV = {"n": 40, "rec": 0, "nonveg": 0.0, "in_domain": True}


def cloud(n=300, seed=0):
    r = np.random.default_rng(seed); o = np.argsort(t := r.uniform(0, 40, n)); return r.uniform(0, 3e4, n)[o], r.uniform(0, 3e4, n)[o], t[o]


def same(a, b): return ((a[:, None] == a) == (b[:, None] == b)).all()


def test_guard_rejects_catalogue_period():
    with pytest.raises(ReservedDataError): assert_dev(["2023-11-03T00:00Z"])
    assert_dev(["2022-01-01T00:00Z"])


def test_links_match_brute_force():
    x, y, t = cloud(); i, j = links(x, y, t, 3500, 5); D = np.hypot(x[:, None] - x, y[:, None] - y); K = np.triu((D <= 3500) & (abs(t[:, None] - t) <= 5), 1)
    assert {tuple(sorted(p)) for p in zip(i, j)} == set(zip(*np.nonzero(K)))


def test_components_ignore_input_order():
    x, y, t = cloud(); p = np.random.default_rng(1).permutation(len(x)); assert same(st_components(x, y, t)[p], st_components(x[p], y[p], t[p]))


def test_components_never_split_when_data_arrive():
    x, y, t = cloud()
    for k in (50, 120, 250):
        a, b = st_components(x[:k], y[:k], t[:k]), st_components(x, y, t)[:k]; assert (((a[:, None] == a)) <= ((b[:, None] == b))).all()


def test_fronts_are_nested_in_events():
    x, y, t = cloud(); f, e = st_components(x, y, t, 2, 5), st_components(x, y, t, 3.5, 5); assert ((f[:, None] == f) <= (e[:, None] == e)).all()


def test_reduced_forms():
    x, y, t = cloud(); assert same(st_dbscan(x, y, t, 3.5, 5, 1), st_components(x, y, t)); assert same(growing_radius(x, y, t, 3.5, 0, 3.5, 5), st_components(x, y, t))


def test_tracker_labels_everything():
    x, y, t = cloud(); assert (object_tracker(x, y, t, 2, 5) >= 0).all()


def test_bcubed_known_values():
    b = bcubed(np.array([0, 0, 1, 1]), np.array([0, 0, 0, 1])); assert b["r"][0] == pytest.approx(5 / 9); assert b["merged_with_other"].tolist() == [True, True]


def test_recurrent_site_never_discards_fire_evidence():
    e = EV | {"rec": 20}
    assert assess(e, CFG)["conclusion"] == "recurrent_source_to_verify"
    assert assess(e, CFG, document_status="externally_confirmed")["conclusion"] == "documented_fire"
    r = assess(e, CFG, burned="burn_scar_detected"); assert r["conclusion"] == "burned_surface_observed" and "fire_evidence_at_recurrent_site" in r["contradictions"]


def test_abstains_outside_domain_and_with_weak_signal():
    r = assess(EV | {"in_domain": False}, CFG); assert "mapped_fire_ge_10ha" in r["missing"] and r["conclusion"] == "thermal_anomaly_insufficient_information"
    assert assess(EV | {"n": 1}, CFG)["conclusion"] == "thermal_anomaly_insufficient_information"


def test_conflict_is_kept_and_no_scar_is_not_absence():
    assert assess(EV, CFG, burned="burn_scar_detected", document_status="externally_refuted")["conclusion"] == "contradictory_evidence"
    a, b = assess(EV, CFG, burned="no_scar_detected"), assess(EV, CFG); assert a["conclusion"] == b["conclusion"] and "burned_surface" in a["missing"]


def test_resolver_only_emits_inference():
    for k in (None, "externally_confirmed", "conflicting"): assert {s["epistemic_level"] for s in assess(EV, CFG, document_status=k)["statements"]} == {"inference"}


def test_production_does_not_import_lab():
    root = Path(__file__).resolve().parents[3] / "humo_platform"; assert not [f for f in root.rglob("*.py") if any("import" in l and ("autonomous_engine_recovery" in l or "from lab" in l or "import lab" in l) for l in f.read_text(encoding="utf-8").splitlines())]


def test_frozen_config_matches_its_hash():
    import hashlib, json
    from lab.engine import load_config
    c = load_config(); h = c.pop("sha256"); assert hashlib.sha256(json.dumps(c, sort_keys=True).encode()).hexdigest() == h


def test_design_was_sealed_and_only_deviations_were_appended():
    import subprocess
    p = Path(__file__).resolve().parents[1]; old = subprocess.run(["git", "show", "b08900b:./EXPERIMENT_DESIGN.md"], cwd=p, capture_output=True, encoding="utf-8").stdout
    if not old: pytest.skip("sealing commit not available")
    head = old.split("## 8. Desv")[0]; assert (p / "EXPERIMENT_DESIGN.md").read_text(encoding="utf-8").startswith(head)
