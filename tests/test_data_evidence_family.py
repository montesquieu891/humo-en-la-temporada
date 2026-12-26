"""SYNTHETIC. External evidence must survive merges: repository side and full runs."""
from datetime import datetime, timedelta, timezone

import pytest

from humo_platform.models.domain import ExternalEvidenceRecord
from humo_platform.models.evidence_family import INHERITED_EVIDENCE_FLAG, annotate_inherited, family_of, merge_family_evidence

T0 = datetime(2014, 1, 10, 5, tzinfo=timezone.utc)


def doc(rid="D1", stance="supports", days=0, **kw):
    return ExternalEvidenceRecord(**{**dict(source_agency="Agencia Inventada", record_id=rid, evidence_type="official_report", verified_at_utc=T0 + timedelta(days=days), stance=stance,
        verification_class="verified_primary_source", source_url="https://example.org/d", archive_sha256="a" * 64, temporal_match=True, spatial_match=True), **kw})


def test_union_keeps_both_sides_and_counts_a_shared_document_once():
    a, b = doc(), doc("D2", "refutes")
    recs, inh = merge_family_evidence("A", ["C", "B"], {"A": [a], "B": [b, doc(days=1)], "C": [doc()]})
    assert sorted((r.record_id, r.stance) for r in recs) == [("D1", "supports"), ("D2", "refutes")]
    assert next(r for r in recs if r.record_id == "D1").verified_at_utc == T0 + timedelta(days=1)
    assert [i["event_id"] for i in inh] == ["B"] and len(inh[0]["evidence_ids"]) == 2


def test_versions_of_one_document_that_disagree_are_all_kept():
    recs, _ = merge_family_evidence("A", ["B"], {"A": [doc()], "B": [doc(stance="refutes", days=9)]})
    assert {r.stance for r in recs} == {"supports", "refutes"}


def test_no_inheritance_is_a_no_op():
    own = [doc("Z"), doc("A")]
    recs, inh = merge_family_evidence("A", ["B"], {"A": own})
    assert recs == own and inh == [] and annotate_inherited(["x"], {"k": 1}, inh) == (["x"], {"k": 1})
    assert annotate_inherited(["x"], {}, [{"event_id": "B", "evidence_ids": ["1"]}])[0] == ["x", INHERITED_EVIDENCE_FLAG]


def test_family_follows_chains_and_rejects_cycles():
    c = {"A": None, "B": "A", "C": "B", "D": None}
    assert family_of("C", c) == ("A", ["B", "C"]) and family_of("A", c) == ("A", ["B", "C"]) and family_of("D", c) == ("D", [])
    with pytest.raises(ValueError):
        family_of("A", {"A": "B", "B": "A"})
