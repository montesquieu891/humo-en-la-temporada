"""Freeze (or verify) SHA-256 checksums of every pre-existing artefact that Phase 1.3.1 must not alter.

usage: baseline_checksums.py freeze|verify
"""
import hashlib, json, subprocess, sys
from datetime import datetime, timezone
from pathlib import Path

OUT = Path("audit/phase_1_3_1/outputs/baseline_checksums.json")
ROOTS = ["audit/phase_1", "audit/phase_1_1", "audit/phase_1_1_1", "audit/phase_1_2", "audit/phase_1_3",
         "audit/phase_1_3_independent", "data/platform/validation/v1_3", "data/platform/derived",
         "migrations/001_init_postgis.sql", "migrations/002_v1_1_0_hardening.sql", "migrations/003_external_evidence.sql",
         "docs/roadmap", "data/platform/pilot_multisensor.db"]
RAW = "data/raw/firms_crudo_sp*.csv"
SKIP_PREFIX = ("data/platform/derived/v1.3.1",)


def git(*a):
    return subprocess.run(["git", *a], capture_output=True, text=True, check=True).stdout.strip()


def collect():
    files = []
    for r in ROOTS:
        p = Path(r)
        files += [p] if p.is_file() else [f for f in p.rglob("*") if f.is_file() and "__pycache__" not in f.parts]
    files += list(Path(".").glob(RAW))
    return {f.as_posix(): hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted(files)
            if not f.as_posix().startswith(SKIP_PREFIX)}


now = {"head": git("rev-parse", "HEAD"), "branch": git("branch", "--show-current"),
       "tags": {t: git("rev-parse", f"{t}^{{commit}}") for t in ("v1.1.0", "v1.1.1")},
       "branch_phase_1_3": git("rev-parse", "phase-1-3/external-validation"),
       "status_porcelain": git("status", "--porcelain").splitlines()}
if sys.argv[1] == "freeze":
    if OUT.exists():
        sys.exit("baseline already frozen")
    OUT.write_text(json.dumps({"frozen_at_utc": datetime.now(timezone.utc).isoformat(), **now, "files": collect()}, indent=1), encoding="utf-8")
    print(len(json.loads(OUT.read_text())["files"]), "files frozen")
else:
    base, cur = json.loads(OUT.read_text(encoding="utf-8")), collect()
    changed = [f for f, h in base["files"].items() if cur.get(f) not in (None, h)]
    missing = [f for f in base["files"] if f not in cur]
    added = [f for f in cur if f not in base["files"]]
    res = {"verified_at_utc": datetime.now(timezone.utc).isoformat(), "files_checked": len(base["files"]), "changed": changed, "missing": missing,
           "added": added, "tags_unchanged": base["tags"] == now["tags"], "phase_1_3_branch_unchanged": base["branch_phase_1_3"] == now["branch_phase_1_3"]}
    OUT.with_name("baseline_verification.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(json.dumps(res, indent=1))
