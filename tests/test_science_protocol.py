"""Evaluation protocol: a used set cannot confirm, a changed plan cannot run, unresolved units never disappear."""
from __future__ import annotations

import json
import subprocess

import numpy as np
import pytest

from humo_platform.validation.protocol import (LockError, Registry, Split, SplitError, bounds, calibration_report, cluster_ci, confirm, decide, make_lock,
                                               required_units, risk_coverage, rogan_gladen, selective_report, simulate_power, verify_lock, widest_ci)

RULE = {"metric": "hit", "threshold": 0.5, "direction": "ge"}
TEST = Split("T", "TEST", "2030-01-01", "2030-12-31", "r")


# ---------------------------------------------------------------- splits
def _reg(tmp_path, *splits):
    r = Registry(tmp_path / "reg.json")
    for s in splits:
        r.register(s, "ana")
    return r


def test_a_set_that_was_looked_at_can_never_confirm(tmp_path):
    r = _reg(tmp_path, TEST)
    r.open("T", "exploratory", "ana")
    assert r.get("T").status == "inspected"
    with pytest.raises(SplitError, match="inspected"):
        r.open("T", "confirmatory", "ana", "x" * 64)


def test_confirmatory_use_spends_the_set_once_and_needs_a_lock(tmp_path):
    r = _reg(tmp_path, TEST)
    with pytest.raises(SplitError, match="lock"):
        r.open("T", "confirmatory", "ana")
    assert r.get("T").status == "unopened"
    r.open("T", "confirmatory", "ana", "x" * 64)
    with pytest.raises(SplitError, match="spent"):
        r.open("T", "confirmatory", "ana", "x" * 64)
    r.open("T", "exploratory", "ana")
    assert r.get("T").status == "spent"


@pytest.mark.parametrize("role", ["DEV", "VALIDATION"])
def test_dev_and_validation_never_confirm(tmp_path, role):
    r = _reg(tmp_path, Split("D", role, "2012-01-01", "2016-06-30", "r"))
    with pytest.raises(SplitError, match="confirmatory"):
        r.open("D", "confirmatory", "ana", "x" * 64)


def test_reserved_set_needs_auditor_environment_and_is_never_exploratory(tmp_path):
    r = _reg(tmp_path, Split("R", "RESERVED", "2030-01-01", "2030-12-31", "r"))
    d = json.loads(r.path.read_text())
    d["developers"] = ["Dev"]
    r.path.write_text(json.dumps(d))
    for kw in (dict(purpose="exploratory", who="aud", env={"HUMO_RESERVED_AUDIT": "1"}), dict(purpose="confirmatory", who="aud", env={}),
               dict(purpose="confirmatory", who="DEV", env={"HUMO_RESERVED_AUDIT": "1"})):
        with pytest.raises(SplitError):
            r.open("R", lock_sha256="x" * 64, **kw)
    assert r.get("R").status == "unopened"
    assert r.open("R", "confirmatory", "aud", "x" * 64, {"HUMO_RESERVED_AUDIT": "1"}).status == "spent"


def test_a_new_test_set_cannot_reuse_dates_already_seen(tmp_path):
    r = _reg(tmp_path, Split("old", "TEST", "2017-07-01", "2022-06-30", "r", "inspected"))
    with pytest.raises(SplitError, match="overlaps"):
        r.register(Split("again", "TEST", "2022-01-01", "2023-01-01", "r"), "ana")
    r.register(Split("elsewhere", "TEST", "2022-01-01", "2023-01-01", "other"), "ana")


def test_editing_the_state_or_the_log_is_detected(tmp_path):
    r = _reg(tmp_path, Split("old", "TEST", "2017-07-01", "2022-06-30", "r", "spent"))
    good = r.path.read_text()
    d = json.loads(good); d["splits"]["old"]["status"] = "unopened"; r.path.write_text(json.dumps(d))
    with pytest.raises(SplitError, match="do not match"):
        r.get("old")
    d = json.loads(good); d["log"][0]["to"] = d["splits"]["old"]["status"] = "unopened"; r.path.write_text(json.dumps(d))
    with pytest.raises(SplitError, match="altered"):
        r.get("old")


# ---------------------------------------------------------------- lock
@pytest.fixture
def repo(tmp_path):
    (tmp_path / "plan.md").write_bytes(b"plan\n"); (tmp_path / "code.py").write_bytes(b"x = 1\n")
    git = lambda *a: subprocess.run(["git", "-C", str(tmp_path), "-c", "user.name=t", "-c", "user.email=t@t", "-c", "core.autocrlf=false", *a], check=True, capture_output=True)
    git("init", "-q")
    make_lock(tmp_path / "lock.json", root=tmp_path, split="T", hypothesis="h", protocol="plan.md", code=["code.py"], config={"a": 1}, rule=RULE)
    return tmp_path, git


def _verify(root, config={"a": 1}, split="T", commit=False):
    return verify_lock(root / "lock.json", root=root, split=split, config=config, require_commit=commit)


def test_lock_detects_changes_but_not_line_endings(repo):
    root, _ = repo
    assert _verify(root)["rule"] == RULE
    (root / "code.py").write_bytes(b"x = 1\r\n"); _verify(root)
    for kw in ({"config": {"a": 2}}, {"split": "U"}):
        with pytest.raises(LockError):
            _verify(root, **kw)
    (root / "code.py").write_bytes(b"x = 2\n")
    with pytest.raises(LockError, match="code.py"):
        _verify(root)
    with pytest.raises(LockError, match="exists"):
        make_lock(root / "lock.json", root=root, split="T", hypothesis="h", protocol="plan.md", code=["code.py"], config={}, rule=RULE)


def test_moving_the_threshold_after_locking_is_detected(repo):
    root, _ = repo
    d = json.loads((root / "lock.json").read_text()); d["rule"]["threshold"] = 0.1; (root / "lock.json").write_text(json.dumps(d))
    with pytest.raises(LockError, match="edited"):
        _verify(root)


def test_lock_must_be_committed_before_use(repo):
    root, git = repo
    with pytest.raises(LockError):
        _verify(root, commit=True)
    git("add", "-A"); git("commit", "-qm", "lock")
    assert len(_verify(root, commit=True)["commit"]) == 40


def test_confirm_spends_the_set_even_if_the_evaluation_crashes(repo):
    root, _ = repo
    r = _reg(root, TEST)
    kw = dict(root=root, split="T", config={"a": 1}, who="ana", require_commit=False)
    with pytest.raises(LockError):
        confirm(r, root / "lock.json", lambda s, c: {}, **(kw | {"config": {"a": 9}}))
    assert r.get("T").status == "unopened"
    with pytest.raises(ZeroDivisionError):
        confirm(r, root / "lock.json", lambda s, c: 1 / 0, **kw)
    assert r.get("T").status == "spent" and "error" in json.loads(r.path.read_text())["log"][-1]["result"]
    with pytest.raises(SplitError):
        confirm(r, root / "lock.json", lambda s, c: {"metric": "hit", "estimate": 1, "ci": [0.9, 1]}, **kw)


def test_confirm_gives_a_three_way_verdict_and_refuses_another_metric(repo):
    root, _ = repo
    kw = dict(root=root, config={"a": 1}, who="ana", require_commit=False, split="T")
    a, b = root / "a", root / "b"; a.mkdir(); b.mkdir()
    out = confirm(_reg(a, TEST), root / "lock.json", lambda s, c: {"metric": "hit", "estimate": 0.6, "ci": [0.4, 0.8]}, **kw)
    assert out["verdict"] == "inconclusive"
    with pytest.raises(LockError, match="registered"):
        confirm(_reg(b, TEST), root / "lock.json", lambda s, c: {"metric": "auc", "estimate": 0.9, "ci": [0.8, 1]}, **kw)


def test_decide():
    assert [decide(c, 0.8, "ge") for c in ([0.8, 0.9], [0.1, 0.79], [0.7, 0.9], None)] == ["pass", "fail", "inconclusive", "inconclusive"]
    assert [decide(c, 0.1, "le") for c in ([0, 0.1], [0.11, 0.3], [0, 0.3])] == ["pass", "fail", "inconclusive"]


# ---------------------------------------------------------------- intervals and bounds
def test_repeated_units_do_not_narrow_the_interval():
    y = np.array([1, 0, 1, 1, 0, 1, 0, 1.0]); c = np.arange(8)
    one, ten = cluster_ci(y, c), cluster_ci(np.repeat(y, 10), np.repeat(c, 10))
    assert ten["estimate"] == one["estimate"] and ten["ci"] == pytest.approx(one["ci"], abs=1e-9)


def test_interval_edge_cases():
    assert cluster_ci([], [])["estimate"] is None
    assert cluster_ci([1, 0, 1], [1, 2, 3])["ci"] is None
    assert cluster_ci([1.0] * 50, [0, 1, 2, 3, 4] * 10)["ci"][0] < 0.6  # 5 clusters, not 50 events
    with pytest.raises(ValueError, match="bounds"):
        cluster_ci([1, np.nan], [0, 1])
    with pytest.raises(ValueError):
        cluster_ci([1, 0], [0, 1], [1, 0])


def test_widest_interval_covers_every_clustering_and_names_the_missing_one():
    y = [1, 1, 1, 0, 0, 0, 1, 0, 1, 0, 1, 1]
    r = widest_ci(y, {"site": range(12), "year": [0, 0, 1, 1, 2, 2, 3, 3, 4, 4, 5, 5], "season": [0, 1] * 6})
    assert r["not_covered"] == ["season"]
    for k in ("site", "year"):
        assert r["ci"][0] <= r["by"][k]["ci"][0] and r["ci"][1] >= r["by"][k]["ci"][1]


def test_linearised_t_covers_better_than_bootstrap_with_few_clusters():
    rng = np.random.default_rng(0); hit = np.zeros(2)
    for _ in range(300):
        p = np.repeat(rng.beta(2, 2, 6), 8); y = (rng.random(48) < p).astype(float)
        r = cluster_ci(y, np.repeat(np.arange(6), 8), reps=300)
        for j, k in enumerate(("ci_bootstrap", "ci")):
            hit[j] += r[k][0] <= 0.5 <= r[k][1] if k in r else 0
    assert hit[1] / 300 >= 0.90 and hit[1] - hit[0] >= 9  # full grid: research/swarm/validation/sim_intervals.json (min 0.91, mean 0.96)


def test_bounds_keep_unresolved_units():
    r = bounds([True] * 8 + [False] * 8 + [None] * 48, {"site": range(64)})
    assert r["bounds"] == [0.125, 0.875] and r["resolved_only"] == 0.5 and r["ci"][0] < 0.125 and r["ci"][1] > 0.875
    assert r["resolved_only_warning"]
    d = bounds([True, False, None, None], {"s": range(4)}, delta=0.1)
    assert d["bounds_delta"] == pytest.approx([0.45, 0.55]) and d["ci"] is None
    assert bounds([None, float("nan")], {"s": range(2)})["bounds"] == [0.0, 1.0]
    w = bounds([True, None], {"s": range(2)}, weights=[1, 3])
    assert w["bounds"] == [0.25, 1.0]


def test_rogan_gladen():
    assert rogan_gladen([0.3, 0.3], [0.8, 0.8], [0.05, 0.05]) == pytest.approx([1 / 3, 1 / 3])
    assert rogan_gladen([0.1, 0.2], [0.3, 0.9], [0.2, 0.35]) is None  # useless test inside the box
    assert rogan_gladen([0.01, 0.02], [0.8, 0.9], [0.05, 0.1]) is None  # fewer positives than false alarms alone would give


# ---------------------------------------------------------------- selective prediction and calibration
def test_abstention_is_reported_with_unknown_truth_as_a_range():
    ans = [True] * 6 + [False] * 6; ok = [True, True, True, True, None, False] + [None] * 6
    r = selective_report(ans, ok, {"site": range(12)}, strata=["a", "b"] * 6)
    assert r["coverage"]["estimate"] == 0.5 and r["error_among_answered"]["bounds"] == pytest.approx([1 / 6, 2 / 6])
    assert set(r["by_stratum"]) == {"a", "b"}


def test_risk_coverage_handles_ties_and_unknowns():
    r = risk_coverage([0.9, 0.9, 0.5, 0.1], [True, False, None, False])
    assert r["coverage"] == [0.5, 0.75, 1.0]
    assert r["risk_min"] == pytest.approx([0.5, 1 / 3, 0.5]) and r["risk_max"] == pytest.approx([0.5, 2 / 3, 0.75])
    good, bad = risk_coverage([4, 3, 2, 1], [1, 1, 0, 0]), risk_coverage([1, 2, 3, 4], [1, 1, 0, 0])
    assert good["aurc_max"] < bad["aurc_max"]


def test_calibration_detects_overconfidence():
    rng = np.random.default_rng(1); p = rng.uniform(0.05, 0.95, 3000); y = (rng.random(3000) < p).astype(float); g = {"site": np.arange(3000)}
    good = calibration_report(p, y, g, reference=0.5, reps=200)
    assert good["recalibration"]["slope"] == pytest.approx(1, abs=0.15) and good["brier_diff_vs_reference"]["ci"][1] < 0
    l = np.log(p / (1 - p)); over = calibration_report(1 / (1 + np.exp(-3 * l)), y, g, reference=0.5, reps=200)
    assert over["recalibration_ci"]["site"]["slope"][1] < 0.6
    assert sum(b["n"] for b in good["reliability"]) == 3000
    with pytest.raises(ValueError):
        calibration_report([0.5], [np.nan], g, 0.5)


# ---------------------------------------------------------------- sample size
def test_power_falls_with_clustering_and_unresolved_units():
    kw = dict(p=0.9, threshold=0.75)
    free = simulate_power(100, icc=0.0, cluster_size=1, **kw)["pass"]
    assert free > simulate_power(100, icc=0.5, cluster_size=4, **kw)["pass"]
    assert simulate_power(100, resolved=0.5, icc=0, cluster_size=1, **kw)["pass"] == 0  # worst case can never clear 0.75
    assert required_units(resolved=0.5, icc=0, cluster_size=1, max_units=200, **kw) is None
    n = required_units(icc=0, cluster_size=1, **kw)
    assert n and simulate_power(n, icc=0, cluster_size=1, **kw)["pass"] >= 0.8
    assert simulate_power(400, 0.75, 0.75, icc=0.2, cluster_size=2)["pass"] <= 0.05  # size of the test at the threshold
