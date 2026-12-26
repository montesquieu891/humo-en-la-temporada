"""Test barrier: no test opens a file reserved for the independent audit, and no test uses the network.

The rules live in scripts/reserved.py (what is covered and what is not is stated there). An independent auditor sets
HUMO_RESERVED_AUDIT=1 to lift it. Tests that read catalogue-period data are also skipped by name.

Markers set here: `postgis` needs HUMO_TEST_POSTGIS_URL; `catalogue_db` also needs a database loaded with the catalogue,
so it cannot run on the empty database of the continuous integration.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import reserved  # noqa: E402

AUDIT_MODE = os.getenv(reserved.AUDIT_VAR) == "1"
is_protected = reserved.is_reserved
RESERVED_TESTS = {
    "test_historical_patagonia_reconstruction_deterministic",
    "test_prospective_sample_is_reproducible_and_disjoint_from_the_original",
    "test_ver007_multisensor_pilot_speed_and_consistency",
    "test_villarrica_nrt_and_sp_both_volcanic_never_confirmed_wildfire",
    "test_multisensor_pilot_and_deterministic_content_sha256",
}
CATALOGUE_DB_TESTS = {
    "test_ver002_migration_002_compatible_with_populated_v1_0_0_and_idempotent",  # copies the database `humo`, 158 events
    "test_postgis_constraints_reject_ungoverned_evidence",  # updates the first evidence row; skips when there is none
}

reserved.install()


def pytest_configure(config):
    config.addinivalue_line("markers", "postgis: needs HUMO_TEST_POSTGIS_URL")
    config.addinivalue_line("markers", "catalogue_db: needs a PostGIS database loaded with the published catalogue")


def pytest_collection_modifyitems(items):
    for it in items:
        name = getattr(it, "originalname", it.name)
        if any("HUMO_TEST_POSTGIS_URL" in str(m.kwargs.get("reason", "")) for m in it.iter_markers("skipif")):
            it.add_marker("postgis")
        if name in CATALOGUE_DB_TESTS:
            it.add_marker("catalogue_db")
        if name in RESERVED_TESTS and not AUDIT_MODE:
            it.add_marker(pytest.mark.skip(reason="reads catalogue-period data; only the independent audit runs it (HUMO_RESERVED_AUDIT=1)"))
