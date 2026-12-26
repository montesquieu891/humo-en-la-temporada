"""scripts/check_repo.py: what a pull request may not contain. The keys below are built at run time and are not real."""
import json
import subprocess

import pytest

import check_repo as C

KEY = "0a1b2c3d" * 4


def test_frozen_files_cannot_change_and_only_audit_reports_may_be_added():
    lock = {"audit/phase_1/X.md": "a", "data/platform/validation/v1_3_1/r.json": "b"}
    assert C.check_frozen(lock | {"README.md": "z", "audit/phase_9/NEW.md": "n"}, lock) == []
    assert C.check_frozen(lock | {"audit/phase_1/X.md": "changed"}, lock) == ["frozen file modified: audit/phase_1/X.md"]
    assert C.check_frozen({"audit/phase_1/X.md": "a"}, lock) == ["frozen file deleted: data/platform/validation/v1_3_1/r.json"]
    assert len(C.check_frozen(lock | {"data/platform/validation/v1_3_1/new.json": "n", "data/processed/firms_x.csv": "n"}, lock)) == 2


@pytest.mark.parametrize("path, bad", [
    ("data/raw/x.csv", True), ("data/raw/.gitkeep", False), ("data/platform/humo.db", True), ("a/layer.parquet", True), (".env", True),
    (".env.platform", True), ("sub/.env.local", True), (".env.example", False), (".env.platform.example", False), ("humo_platform/config.py", False),
    ("data/platform/territorial/checks.json", False), ("scene.tif", True),
])
def test_data_and_secret_files(path, bad):
    assert bool(C.check_names([path])) is bad


@pytest.mark.parametrize("line, kind", [
    (f"FIRMS_KEY={KEY}", "FIRMS or MAP key"), (f"https://x/api/area/csv/{KEY}/VIIRS", "FIRMS key in a URL"), ("t = 'apify_" + "api_" + "a" * 30 + "'", "Apify token"),
    ("postgresql+psycopg://humo:" + "hunter22@db:5432/humo", "database password"), ("postgresql://humo:humo_dev_password@localhost/humo", None),
    ("postgresql://${U}:${P}@postgis/humo", None), ("FIRMS_KEY=your_32_char_firms_map_key", None), (f"sha256: {KEY}{KEY}", None),
])
def test_secret_patterns(line, kind):
    assert C.secret_kind(line) == kind


def test_history_finds_what_a_later_commit_removed_and_never_prints_it(tmp_path, monkeypatch):
    def git(*a):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.org", "-c", "commit.gpgsign=false", *a], cwd=tmp_path, check=True, capture_output=True)
    git("init", "-q", "-b", "main")
    (tmp_path / "a.txt").write_text("a\n")
    git("add", "."); git("commit", "-qm", "base"); git("tag", "base")
    (tmp_path / "a.txt").write_text(f"FIRMS_KEY={KEY}\n")
    (tmp_path / "x.parquet").write_text("x")
    git("add", "."); git("commit", "-qm", "adds")
    (tmp_path / "a.txt").write_text("a\n")
    (tmp_path / "x.parquet").unlink()
    git("add", "."); git("commit", "-qm", "removes")
    monkeypatch.setattr(C, "ROOT", tmp_path)
    monkeypatch.setattr(C, "LOCK", tmp_path / "lock.json")
    monkeypatch.setattr(C, "EXCLUDE", [])  # the test barrier refuses any command that names reserved files, even to exclude them
    (tmp_path / "lock.json").write_text("{}")
    assert C.main([]) == 0
    out = C.check_history("base")
    assert len(out) == 2 and "x.parquet" in out[0] and "a.txt" in out[1] and KEY not in str(out)
    assert C.main(["--base", "base"]) == 1 and C.main(["--base", "no-such-revision"]) == 2


def test_the_lock_covers_the_reserved_and_published_files():
    lock = json.loads(C.LOCK.read_text(encoding="utf-8"))
    assert any("prospective_validation_sample" in p for p in lock) and any(p.startswith("audit/") for p in lock)
    assert any(p.startswith("data/platform/validation/v1_3_1/satellite/") for p in lock)
