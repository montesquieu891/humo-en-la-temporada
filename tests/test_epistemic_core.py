"""Acceptance criteria of EPISTEMIC_CORE_SPEC section 10 that need no PostgreSQL and no catalogue: A1, A3, A6, A7, A8, A12.

Events are SYNTHETIC: a made-up detection track run through the real associator. A5, A9 on real exports, and A2, A4, A10
(database) are not covered here.
"""
import ast
import json
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from pathlib import Path

import jsonschema
import pytest
from pydantic import ValidationError

import humo_platform
from humo_platform.engine.associator import associate_detections
from humo_platform.epistemic import types as T
from humo_platform.models.evidence_family import INHERITED_EVIDENCE_FLAG, SPLIT_FLAG
from humo_platform.epistemic.fire_events import FLAG_TO_LIMITATIONS, UnsupportedEvent, adapt_event
from humo_platform.epistemic.identity import NonReproducibleResult, assertion_id, content_sha256, detection_set_sha256, record_draft
from humo_platform.epistemic.registry import DETECTION_FIELD_CLASS, EVENT_FIELD_CLASS, PREDICATES, core_methods
from humo_platform.epistemic.rules import StoredRef, check_publishable
from humo_platform.models.domain import DetectionRecord, FireEventRecord

ROOT = Path(humo_platform.__file__).parent
SCHEMA = json.loads((ROOT / "epistemic" / "envelope_schema.json").read_text(encoding="utf-8"))
NOW = datetime(2015, 6, 1, tzinfo=timezone.utc)
VERSION = "synthetic+ec1"


def detections(n=6):
    t0 = datetime(2015, 2, 1, 5, 50, tzinfo=timezone.utc)
    out = []
    for i in range(n):
        t = t0 + timedelta(hours=12 * (i // 2))
        out.append(DetectionRecord(
            detection_uid=f"syn-{i}", run_id="r", source_product="VIIRS_SNPP_SP", sensor_family="VIIRS", satellite="N", instrument="VIIRS",
            processing_tier="SP", version="2", latitude=-42.0 + 0.004 * i, longitude=-71.0, acq_date=t.date().isoformat(),
            acq_time_hhmm=t.strftime("%H%M"), acq_datetime_utc=t, acq_datetime_local=t.isoformat(), brightness_primary_k=340.0,
            brightness_secondary_k=290.0, frp_mw=5.0 + i, scan_km=0.4, track_km=0.4, footprint_radius_km=0.22, daynight="N",
            confidence_raw="n", confidence_tier="nominal", firms_type=0, source_class="presumed_vegetation", raw_file_or_url="synthetic",
            ingested_at_utc=NOW))
    return out


def adapted(dets=None, **change):
    dets = dets or detections()
    ev = associate_detections(all_detections_ordered=dets, engine_version="synthetic").events[0].model_dump() | change
    return adapt_event(ev, [d.model_dump() for d in dets], config_hash="0123456789abcdef", processed_at=NOW,
                       localities_version="synthetic@1", localities_sha256="c" * 64)


def draft(**change):
    """The envelope-area assertion as a plain dict, with changes: the starting point of every mutation."""
    a = next(x for x in adapted() if x.predicate == "thermal_envelope_area")
    return a.model_dump() | change


def envelope(d):
    """JSON envelope of an assertion dict; tolerates the invalid ones, which is what A1 feeds it."""
    j = json.loads(json.dumps(d, default=lambda o: o.isoformat()))
    j.pop("run_id", None)
    return j | {"assertion_id": "ASR-" + "0" * 24, "schema_version": "1.0", "gate": {"module": "event", "status": "pending"},
                "display_label": PREDICATES[d["predicate"]].label_es}


ref = lambda level: {"kind": "assertion", "ref": "ASR-x", "epistemic_level": level, "content_sha256": None}
MUTATIONS = {
    "simulation disguised as observation": dict(epistemic_level="observation", origin="ingested", inputs=[ref("simulation")]),
    "observation computed by HUMO": dict(epistemic_level="observation", origin="computed"),
    "estimate fed by a forecast": dict(inputs=[ref("forecast")]),
    "external confirmation issued by HUMO": dict(epistemic_level="external_confirmation", origin="computed"),
    "forecast without issue date": dict(epistemic_level="forecast"),
    "simulation without scenario": dict(epistemic_level="simulation"),
    "failure reported as zero": dict(result_status="failed", value=0.0),
    "verified absence without coverage": dict(result_status="verified_absence", value=None),
    "interval without level or basis": dict(uncertainty={"kind": "interval", "lower": 1, "upper": 2}),
    "probability without calibration": dict(uncertainty={"kind": "calibrated_probability", "p": 0.7}),
}


@pytest.mark.parametrize("name", MUTATIONS)
def test_a1_mutations_fail_in_types_and_in_schema(name):
    d = draft(**MUTATIONS[name])
    with pytest.raises(ValidationError):
        T.ASSERTION_ADAPTER.validate_python(d)
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(envelope(d), SCHEMA)


def test_adapted_events_match_types_and_schema():
    drafts = adapted()
    assert [a.predicate for a in drafts] == list(PREDICATES)
    for a in drafts:
        jsonschema.validate(envelope(a.model_dump()), SCHEMA)
        assert T.revalidate(a) == a and a.uncertainty.kind == "not_quantified"


APPROVED = {k: replace(m, gate_status="approved") for k, m in core_methods(VERSION, "test").items()}
publishable = lambda a, methods=APPROVED, lookup=lambda _: None: check_publishable(a, methods, PREDICATES, lookup)


def test_a3_a_simulated_input_is_never_published_as_something_else():
    a = next(x for x in adapted() if x.predicate == "thermal_envelope_area")
    sim = T.InputRef(kind="assertion", ref="ASR-sim", epistemic_level="simulation")
    with pytest.raises(ValidationError):
        T.Estimate(**(a.model_dump() | {"inputs": [sim]}))
    for forged in (a.model_copy(update={"inputs": (sim,)}), T.Estimate.model_construct(**(dict(a) | {"inputs": (sim,)}))):
        with pytest.raises(ValidationError):
            publishable(forged)
        with pytest.raises(ValidationError):
            record_draft({}, forged)
    stored = lambda _: StoredRef("simulation", "published")
    lying = a.model_copy(update={"inputs": (sim.model_copy(update={"epistemic_level": "estimate"}),)})
    assert [v.rule for v in publishable(lying, lookup=stored)] == ["E-02"]
    # The spec missed this route: declaring the assertion as a file skipped the lookup.
    hidden = a.model_copy(update={"inputs": (sim.model_copy(update={"epistemic_level": "estimate", "kind": "raw_file"}),)})
    assert [v.rule for v in publishable(hidden, lookup=stored)] == ["E-02"]


def test_a6_a_provider_correction_changes_the_set_hash_and_the_derived_ids():
    before, dets = detections(), detections()
    dets[0] = dets[0].model_copy(update={"frp_mw": 99.0})
    assert detection_set_sha256(d.model_dump() for d in before) != detection_set_sha256(d.model_dump() for d in dets)
    assert detection_set_sha256(d.model_dump() for d in before) == detection_set_sha256(d.model_dump() for d in reversed(before))
    assert not {assertion_id(a) for a in adapted(before)} & {assertion_id(a) for a in adapted(dets)}


def test_a7_same_id_with_other_content_is_an_error():
    index, a = {}, next(x for x in adapted() if x.predicate == "thermal_envelope_area")
    assert record_draft(index, a) == record_draft(index, a.model_copy(update={"processed_at": NOW + timedelta(days=1), "run_id": "other"}))
    with pytest.raises(NonReproducibleResult):
        record_draft(index, a.model_copy(update={"value": a.value + 1}))
    assert index == {assertion_id(a): content_sha256(a)}
    # A failure does not take the place of the later success.
    failed = a.model_copy(update={"result_status": "failed", "value": None, "run_id": "r1"})
    assert record_draft(index, failed) != assertion_id(a) and len(index) == 2


@pytest.mark.parametrize("model, classes", [(DetectionRecord, DETECTION_FIELD_CLASS), (FireEventRecord, EVENT_FIELD_CLASS)])
def test_a8_every_stored_field_has_exactly_one_class(model, classes):
    listed = [f for fields in classes.values() for f in fields]
    assert sorted(listed) == sorted(model.model_fields)


def test_a12_nothing_is_publishable_while_gates_are_pending():
    drafts = adapted()
    assert all([v.rule for v in publishable(a, core_methods(VERSION, "test"))] == ["E-08"] for a in drafts)
    assert all(publishable(a) == [] for a in drafts)  # the gate, and nothing else, was stopping them


@pytest.mark.parametrize("change, rule", [
    ({"method_id": "nobody"}, "E-01"), ({"unit": "ha"}, "E-09"), ({"value": -1.0}, "E-10"), ({"value": {"km2": 1.0}}, "E-09"),
    ({"predicate": "burned_area"}, "E-09"), ({"inputs": [ref("estimate")]}, "E-06"),
    ({"result_status": "verified_absence", "value": None, "coverage": {"footprint_ref": "x", "fraction": 0.5}}, "E-05"),
])
def test_each_publication_rule_fires(change, rule):
    assert rule in {v.rule for v in publishable(T.Estimate(**draft(**change)))}


def test_esp04_every_flag_an_event_can_carry_has_a_mapping():
    tree = ast.parse((ROOT / "engine" / "classifier.py").read_text(encoding="utf-8"))
    emitted = {n.args[0].value for n in ast.walk(tree) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
               and n.func.attr == "append" and getattr(n.func.value, "id", "") == "uncertainty_flags"}
    emitted |= {INHERITED_EVIDENCE_FLAG, SPLIT_FLAG}  # added by the associator
    assert len(emitted) >= 18 and emitted == set(FLAG_TO_LIMITATIONS)


def test_adapter_refuses_what_it_cannot_represent():
    assert adapted(lifecycle_status="merged") == []
    for change in ({"external_confirmation_status": "externally_confirmed"}, {"uncertainty_flags_json": '["new_flag"]'}, {"active_detection_count": 99}):
        with pytest.raises(UnsupportedEvent):
            adapted(**change)
    a = next(x for x in adapted(uncertainty_flags_json='["recurrent_heat_site_requires_verification"]') if x.predicate == "thermal_event_class")
    assert "recurrent_heat_site" in a.limitations
