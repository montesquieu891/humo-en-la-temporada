"""The barrier of scripts/reserved.py. Reserved names are used only as names: no such file is present or opened."""
import os
import shutil
import socket
import sqlite3
import subprocess
import sys
from pathlib import Path

import pandas as pd
import pyarrow.parquet as pq
import pytest
import requests

import reserved
from conftest import AUDIT_MODE, is_protected

pytestmark = pytest.mark.skipif(AUDIT_MODE, reason="barrier lifted for the audit")
ROOT = Path(__file__).resolve().parents[1]
RAW = "data/raw/firms_crudo_sp.csv"
PARQUET = "data/platform/derived/v1.3.1/events.parquet"


@pytest.mark.parametrize("path", [
    RAW, RAW.upper(), RAW.encode(), ROOT / RAW, f"{ROOT}/tests/../{RAW}", PARQUET, "data/platform/humo_platform.db",
    "data/processed/firms_eventos.csv", "data/processed/sheets/focos.csv", "audit/phase_9/x.md", "docs/platform/OPERATIONS.md",
    "file:data/platform/humo_platform.db?mode=ro", (ROOT / "data/platform/humo_platform.db").as_uri(),
    *[f"{r}{RAW}" for r in reserved.ROOTS],
])
def test_reserved_paths(path):
    assert is_protected(path)


def test_paths_that_are_not_reserved(tmp_path):
    for p in ("data/platform/validation/v1_3/validation_metrics.json", "data/platform/territorial/checks.json", 3, None, ":memory:",
              tmp_path / "data/platform/derived/x.parquet", "docs/platform/ARCHITECTURE.md", "humo_platform/audit/x.py"):
        assert not is_protected(p)


def test_python_readers_and_writers_are_refused(tmp_path):
    ok = tmp_path / "x"
    ok.write_text("1")
    for call in (
        lambda: open(RAW), lambda: os.open(RAW, os.O_RDONLY), lambda: open(RAW.encode()), lambda: Path(RAW).read_text(),
        lambda: pd.read_csv(RAW), lambda: sqlite3.connect("data/platform/humo_platform.db"), lambda: shutil.copy2(RAW, ok),
        lambda: shutil.copyfile(ok, RAW), lambda: os.remove(RAW), lambda: os.replace(ok, RAW), lambda: os.link(RAW, tmp_path / "l"),
    ):
        with pytest.raises(PermissionError, match="reserved"):
            call()


def test_native_readers_are_refused(tmp_path, monkeypatch):
    import geopandas as gpd
    import pyarrow.dataset as ds
    for call in (lambda: pq.read_table(PARQUET), lambda: pq.ParquetFile(PARQUET), lambda: pq.read_table(source=PARQUET), lambda: ds.dataset(PARQUET),
                 lambda: ds.dataset([PARQUET]), lambda: pd.read_parquet(PARQUET), lambda: gpd.read_parquet(PARQUET),
                 lambda: gpd.read_file("data/raw/firms.gpkg")):
        with pytest.raises(PermissionError, match="reserved"):
            call()
    good = tmp_path / "data/platform/derived/v1/x.parquet"
    good.parent.mkdir(parents=True)
    pd.DataFrame({"a": [1]}).to_parquet(good)
    assert pq.read_table(good).num_rows == pq.ParquetFile(good).metadata.num_rows == len(pd.read_parquet(good.parent)) == 1
    # A folder of the repository that contains reserved files. Simulated: the temporary folder plays the repository.
    monkeypatch.setattr(reserved, "ROOTS", (str(tmp_path).replace("\\", "/").lower() + "/",))
    with pytest.raises(PermissionError, match="folder|reserved"):
        ds.dataset(str(tmp_path / "data"))


def test_links_to_reserved_files_are_refused(tmp_path, monkeypatch):
    target = tmp_path / "repo/data/raw/firms_x.csv"
    target.parent.mkdir(parents=True)
    target.write_text("synthetic")
    link = tmp_path / "link"
    if os.name == "nt":  # a junction needs no special privilege
        import _winapi
        _winapi.CreateJunction(str(target.parent), str(link))
    else:
        link.symlink_to(target.parent)
    monkeypatch.setattr(reserved, "ROOTS", (str(tmp_path / "repo").replace("\\", "/").lower() + "/",))
    with pytest.raises(PermissionError, match="reserved"):
        (link / "firms_x.csv").read_text()


@pytest.mark.parametrize("cmd", [
    ["git", "show", f"HEAD:{RAW}"], ["git", "show", "HEAD:audit/phase_1/x.md"], [sys.executable, "-c", f"open('{RAW}')"],
    [sys.executable, str(ROOT / "audit/phase_1/scripts/x.py")], f"cat {RAW}",
])
def test_commands_that_name_reserved_files_are_refused(cmd):
    with pytest.raises(PermissionError, match="reserved"):
        subprocess.run(cmd, shell=isinstance(cmd, str))


def test_python_children_inherit_the_barrier(tmp_path):
    code = "import os; p=os.path.join('data','ra'+'w','firms_x.csv')\ntry: open(p)\nexcept PermissionError as e: print('refused', 'reserved' in str(e))"
    out = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True, check=True).stdout
    assert out.split() == ["refused", "True"]
    # A plain path outside the repository is not blocked.
    f = tmp_path / "data/raw/firms_x.csv"
    f.parent.mkdir(parents=True)
    f.write_text("synthetic")
    assert subprocess.run([sys.executable, "-c", f"print(open({f.as_posix()!r}).read())"], capture_output=True, text=True, check=True).stdout.strip() == "synthetic"


def test_network_is_refused_and_loopback_is_not():
    for call in (lambda: socket.create_connection(("192.0.2.1", 80), timeout=1), lambda: socket.getaddrinfo("example.org", 443)):
        with pytest.raises(PermissionError, match="network"):
            call()
    with pytest.raises((PermissionError, requests.ConnectionError)):
        requests.get("https://example.org", timeout=1)
    srv = socket.create_server(("127.0.0.1", 0))
    socket.create_connection(srv.getsockname(), timeout=1).close()
    srv.close()
