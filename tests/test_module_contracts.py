import importlib.util
from pathlib import Path

import pytest
from pydantic import ValidationError

from conftest import AUDIT_MODE, is_protected
from humo_platform.intelligence.contracts import Finding

BASE = dict(
    question="thermal_signal", subject={"type": "event", "id": "E"}, engine_id="x", engine_version="1",
    epistemic_level="inference", result_status="value", value=1.0,
    uncertainty={"kind": "not_quantified", "reason": "test"},
    inputs=[{"kind": "detection_set", "ref": "d", "epistemic_level": "detection"}],
)


def test_valid_finding():
    assert Finding(**BASE).maturity == "experimental"
    assert Finding(**(BASE | {"contract_version": "1.0"}))  # findings stored before 1.1 still load
    assert Finding(**(BASE | {"question": "site_context", "recurrent_or_static": False}))


@pytest.mark.parametrize("change", [
    {"value": None},
    {"value": float("nan")},
    {"result_status": "failed"},
    {"result_status": "insufficient_data", "value": None, "stance": "contradicts"},
    {"result_status": "verified_absence", "value": None},
    {"question": "site_context", "stance": "contradicts", "recurrent_or_static": True},
    {"question": "site_context"},  # must state recurrent_or_static
    {"recurrent_or_static": False},  # and nothing else may
    {"stance": "contradicts"},  # a weak signal does not deny a fire
    {"question": "burned_surface", "stance": "contradicts"},  # neither does an image without a scar
    {"question": "documentary_evidence", "epistemic_level": "external_confirmation", "stance": "supports"},  # no document cited
    {"epistemic_level": "external_confirmation"},
    {"question": "documentary_evidence"},
    {"inputs": []},
    {"inputs": [{"kind": "assertion", "ref": "s", "epistemic_level": "simulation"}]},
])
def test_forbidden_findings(change):
    with pytest.raises(ValidationError):
        Finding(**(BASE | change))


@pytest.mark.skipif(AUDIT_MODE, reason="barrier lifted for the audit")
def test_reserved_files_cannot_be_opened():
    for p in ("data/raw/firms_crudo_sp.csv", "data/platform/validation/v1_3_1/catalog_142_with_sites.csv"):
        assert is_protected(p)
        with pytest.raises(PermissionError):
            open(p)
    assert not is_protected("data/platform/validation/v1_3/validation_metrics.json")


# --- Dependency rules (docs/architecture/TARGET_ARCHITECTURE.md section 4), read from the source by import analysis.
_spec = importlib.util.spec_from_file_location("measure", Path(__file__).resolve().parents[1] / "docs" / "architecture" / "measure.py")
measure = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(measure)

ENGINES = {"thermal", "burn", "source", "evidence"}
BASE_LAYER = {"time_utils", "models", "engine.geo", "logging_utils"}
# Every package lists what it may import besides itself. A package that is not here has no dependency rule yet.
ALLOWED = {
    "epistemic": {"time_utils"},
    "intelligence": {"epistemic", "time_utils"},
    "thermal": BASE_LAYER | {"epistemic", "intelligence.contracts"},
    "burn": BASE_LAYER | {"epistemic", "intelligence.contracts", "validation.s2_dnbr", "validation.s2_radiometry", "validation.mcd64a1"},
    "source": BASE_LAYER | {"epistemic", "intelligence.contracts", "engine.site_history", "engine.reference_sources"},
    "evidence": BASE_LAYER | {"epistemic", "intelligence.contracts", "engine.evidence_policy"},
    "models": {"time_utils"},
    "engine": {"models", "time_utils"},
    "ingestion": BASE_LAYER,
    "territory": BASE_LAYER,
    # Debt: the repository re-classifies events and writes user text. It may shrink, never grow.
    "storage": BASE_LAYER | {"engine.classifier", "engine.evidence_policy", "engine.product_text"},
}


def violations(graph):
    out = []
    for module, targets in graph.items():
        package = module.split(".")[1] if "." in module else ""
        for target in targets:
            name = target.partition(".")[2]
            if package in ALLOWED and name.split(".")[0] != package and not any(name == a or name.startswith(a + ".") for a in ALLOWED[package]):
                out.append(f"{module} -> {target}")
    # The new engines and the resolver are experimental: the default pipeline must not reach them, not even indirectly.
    live = measure.reachable(graph, ["humo_platform.pipeline"])
    out += [f"pipeline reaches {m}" for m in sorted(live) if "." in m and m.split(".")[1] in ENGINES | {"intelligence", "epistemic", "product"}]
    return out + [f"cycle: {c}" for c in measure.cycles(graph)]


def test_dependency_rules():
    assert violations(measure.imports()) == []


@pytest.mark.parametrize("module, code, expected", [
    ("thermal.x", "from humo_platform.source import y", "thermal.x -> humo_platform.source.y"),
    ("burn.x", "def f():\n    from humo_platform.intelligence.resolver import resolve", "burn.x -> humo_platform.intelligence.resolver"),
    ("epistemic.x", "from ..burn import y", "epistemic.x -> humo_platform.burn.y"),
    ("engine.x", "import humo_platform.intelligence.contracts", "engine.x -> humo_platform.intelligence.contracts"),
    ("pipeline", "import humo_platform.engine.x", "pipeline reaches humo_platform.intelligence.contracts"),
])
def test_the_rules_catch_each_kind_of_violation(tmp_path, module, code, expected):
    """The scanner is exercised on a small fake package, so a green test above means something."""
    files = {"engine.x": "import humo_platform.intelligence.contracts", "intelligence.contracts": "", "intelligence.resolver": "",
             "source.y": "", "burn.y": "", "pipeline": ""} | {module: code}
    root = tmp_path / "humo_platform"
    for name, text in files.items():
        p = root / (name.replace(".", "/") + ".py")
        p.parent.mkdir(parents=True, exist_ok=True)
        (p.parent / "__init__.py").touch()
        p.write_text(text, encoding="utf-8")
    assert any(expected in v for v in violations(measure.imports(root)))
