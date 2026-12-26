"""Independent verification V4: architecture, exports, logs and the reserved-data barrier. Synthetic data only."""
import hashlib
import io
import json
import sqlite3
import sys
from pathlib import Path

import pytest
from pydantic import ValidationError

import humo_platform.storage.geoparquet as G
from humo_platform.intelligence.contracts import Finding
from humo_platform.logging_utils import get_logger, redact_text

ROOT = Path(G.__file__).resolve().parents[2]
EMPTY = dict(detections=[], events=[], links=[], merges=[], engine_version="1", config_hash="c")


def finding(question="burned_surface", **kw):
    return Finding(**(dict(question=question, subject={"type": "event", "id": "E"}, engine_id="x", engine_version="1", epistemic_level="inference",
                           result_status="value", value=1.0, uncertainty={"kind": "not_quantified", "reason": "synthetic"},
                           inputs=[{"kind": "stac_item", "ref": "r", "epistemic_level": "observation"}]) | kw))


def test_rt23_interrupted_overwrite_keeps_the_previous_version(tmp_path, monkeypatch):
    out = G.export_versioned_geoparquet(tmp_path, "1", **EMPTY)
    before = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in out.iterdir()}

    real = G.gpd.GeoDataFrame.to_parquet
    calls = []

    def partial(self, path, *a, **k):  # the first file is written, then the process dies
        if calls:
            raise KeyboardInterrupt
        calls.append(path)
        self["changed"] = []
        return real(self, path, *a, **k)

    monkeypatch.setattr(G.gpd.GeoDataFrame, "to_parquet", partial)
    with pytest.raises(KeyboardInterrupt):
        G.export_versioned_geoparquet(tmp_path, "1", overwrite=True, **EMPTY)
    assert {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in out.iterdir()} == before


def test_rt24_the_exporter_itself_refuses_a_tag_that_leaves_the_folder(tmp_path):
    base = tmp_path / "a/b/derived"
    base.mkdir(parents=True)
    try:
        out = G.export_versioned_geoparquet(base, "x/../../escaped", **EMPTY)
    except ValueError:
        return
    assert base.resolve() in out.resolve().parents


def test_rt25_a_second_secret_on_an_existing_logger_is_redacted():
    get_logger("v4.second", secrets=["FIRSTKEY123"])
    log = get_logger("v4.second", secrets=["SECONDKEY456"])
    log.handlers[0].stream = buf = io.StringIO()
    log.info("key SECONDKEY456")
    assert "SECONDKEY456" not in buf.getvalue()


def test_rt25_secrets_inside_nested_fields_are_redacted():
    log = get_logger("v4.nested", secrets=["FIRSTKEY123"])
    log.handlers[0].stream = buf = io.StringIO()
    log.info("m", extra={"extra_fields": {"urls": ["x/FIRSTKEY123"], "d": {"k": "FIRSTKEY123"}}})
    assert "FIRSTKEY123" not in buf.getvalue()


@pytest.mark.parametrize("text, secret", [("https://x/?MAP_KEY=abcdef0123456789", "abcdef0123456789"), ("Authorization: Bearer abcdefghijk", "abcdefghijk"),
                                          ("password=hunter22xx", "hunter22xx"), ("postgresql://u:p@ss99w@h/d", "ss99w")])
def test_rt25_common_secret_shapes_are_redacted(text, secret):
    assert secret not in redact_text(text)


def test_rt27_a_negligible_coverage_is_not_a_verified_absence():
    with pytest.raises(ValidationError):
        finding(result_status="verified_absence", value=None, coverage={"footprint_ref": "f", "fraction": 1e-9})


def test_rt27_zero_burned_surface_needs_coverage():
    with pytest.raises(ValidationError):
        finding(value=0.0, unit="ha")


def test_zero_hectares_cannot_support_a_fire():
    """resolve() answers burned_surface_observed for a finding of 0 ha."""
    with pytest.raises(ValidationError):
        finding(value=0.0, unit="ha", stance="supports", coverage={"footprint_ref": "f", "fraction": 1.0})


def test_rt28_a_validated_value_cannot_be_changed():
    f = finding(value={"ha": 1.0})
    try:
        f.value["ha"] = float("nan")
    except TypeError:
        pass
    assert f.value["ha"] == 1.0


def test_rt28_a_thermal_signal_cannot_be_an_area():
    with pytest.raises(ValidationError):
        finding("thermal_signal", value=5.0, unit="ha", stance="supports")


def test_the_dependency_rule_also_covers_epistemic_and_product(tmp_path):
    sys.path.insert(0, str(ROOT / "tests"))
    from test_module_contracts import measure, violations
    root = tmp_path / "humo_platform"
    for name, text in {"pipeline": "import humo_platform.epistemic.x\nimport humo_platform.product.y", "epistemic.x": "", "product.y": ""}.items():
        p = root / (name.replace(".", "/") + ".py")
        p.parent.mkdir(parents=True, exist_ok=True)
        (p.parent / "__init__.py").touch()
        p.write_text(text, encoding="utf-8")
    assert {"epistemic", "product"} <= {v.split("humo_platform.")[-1].split(".")[0] for v in violations(measure.imports(root))}


def test_architecture_metrics_file_is_utf8_and_current():
    import importlib.util
    spec = importlib.util.spec_from_file_location("measure_v4", ROOT / "docs/architecture/measure.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    stored = json.loads((ROOT / "docs/architecture/architecture_metrics.json").read_text(encoding="utf-8"))
    assert stored["modules"] == m.report()["modules"]


def _fake_repo(tmp_path, monkeypatch):
    sys.path.insert(0, str(ROOT / "scripts"))
    import reserved
    monkeypatch.setattr(reserved, "ROOTS", (str(tmp_path).replace("\\", "/").lower() + "/",))
    reserved.install()  # tests/conftest.py already does it; harmless when repeated


def test_barrier_covers_sqlite_attach(tmp_path, monkeypatch):
    db = tmp_path / "data/platform/h.db"
    db.parent.mkdir(parents=True)
    c = sqlite3.connect(db)
    c.execute("create table t(a)")
    c.commit()
    c.close()
    _fake_repo(tmp_path, monkeypatch)
    m = sqlite3.connect(":memory:")
    try:
        with pytest.raises((PermissionError, sqlite3.DatabaseError)):
            m.execute("attach database ? as d", (str(db),)).connection.execute("select * from d.t").fetchall()
    finally:
        m.close()


def test_barrier_covers_pyarrow_with_an_explicit_filesystem(tmp_path, monkeypatch):
    import pandas as pd
    import pyarrow.fs as fs
    import pyarrow.parquet as pq
    p = tmp_path / "data/platform/derived/v1/e.parquet"
    p.parent.mkdir(parents=True)
    pd.DataFrame({"a": [1]}).to_parquet(p)
    _fake_repo(tmp_path, monkeypatch)
    with pytest.raises(PermissionError):
        pq.read_table("e.parquet", filesystem=fs.SubTreeFileSystem(str(p.parent), fs.LocalFileSystem()))


@pytest.mark.parametrize("glob", ["data/platform/../raw/zz*.csv", "data/r?w/zz*.csv", "data/processed/zz*.csv"])
def test_cli_refuses_every_spelling_of_the_reserved_folders(glob, monkeypatch):
    from humo_platform import cli
    from humo_platform.config import Settings
    monkeypatch.delenv("HUMO_RESERVED_AUDIT", raising=False)
    monkeypatch.chdir(ROOT)
    with pytest.raises(cli.UsageError):
        cli._check_request(cli.build_parser().parse_args(["reconstruct-history", "--raw-glob", glob]), Settings())
