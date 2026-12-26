"""v1.3.2: honest wording, Cordón Caulle emission point, site history, raw-data backup."""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

import pandas as pd
import pytest

from humo_platform.config import Settings
from humo_platform.engine.associator import associate_detections
from humo_platform.engine.classifier import classify_event_evidence
from humo_platform.engine.product_text import LABELS_ES, NO_AREA_ES, describe_event
from humo_platform.engine.reference_sources import match_emission_point, match_reference_volcano
from humo_platform.engine.site_history import SiteHistory
from humo_platform.ingestion.normalizer import normalize_firms_dataframe
from humo_platform.models.domain import EvidenceTier, ExternalEvidenceRecord
from humo_platform.pipeline import HumoPipeline
from src.respaldo_datos import crear, restaurar, verificar

T0 = datetime(2020, 1, 15, 5, 0, tzinfo=timezone.utc)
CAULLE = (-40.5213, -72.1475)


def dets(rows):
    """rows: (lat, lon, datetime)"""
    df = pd.DataFrame([{
        "latitude": la, "longitude": lo, "bright_ti4": 330.0, "bright_ti5": 288.0, "scan": 0.4, "track": 0.4, "acq_date": t.strftime("%Y-%m-%d"),
        "acq_time": int(t.strftime("%H%M")), "satellite": "N", "instrument": "VIIRS", "confidence": "n", "version": "2", "frp": 10.0, "daynight": "N", "type": 0,
    } for la, lo, t in rows])
    return normalize_firms_dataframe(df, "r1", "t.csv", "VIIRS_SNPP_SP")


def fire(lat, lon, t=T0):
    return [(lat, lon, t), (lat + 0.002, lon, t + timedelta(hours=12)), (lat, lon + 0.002, t + timedelta(hours=24))]


# ---------------------------------------------------------------- site history
def test_recurrent_site_is_flagged_but_keeps_its_tier():
    past = [(-41.17, -71.35, T0 - timedelta(days=k)) for k in (60, 120, 200)]
    ev = max(associate_detections(dets(past + fire(-41.17, -71.35))).events, key=lambda e: e.first_seen_utc)
    alone = associate_detections(dets(fire(-41.17, -71.35))).events[0]
    assert "recurrent_heat_site_requires_verification" in json.loads(ev.uncertainty_flags_json)
    assert json.loads(ev.classification_rationale_json)["site_history"]["distinct_months"] == 3
    assert ev.evidence_tier == alone.evidence_tier == "probable_wildfire"


def test_history_is_causal_and_local():
    h = SiteHistory(dets([(-41.17, -71.35, T0 + timedelta(days=k)) for k in (1, 40, 80, 120)] + [(-41.17, -71.35, T0 - timedelta(days=k)) for k in (5, 20)]
                         + [(-41.19, -71.35, T0 - timedelta(days=k)) for k in (60, 120, 200)]))
    assert h.at(-41.17, -71.35, T0)["distinct_months"] == 0


def test_short_archive_is_insufficient_not_clean():
    short = SiteHistory(dets([(-43.0, -71.0, T0 - timedelta(days=300)), (-41.17, -71.35, T0)])).at(-41.17, -71.35, T0)
    full = SiteHistory(dets([(-43.0, -71.0, T0 - timedelta(days=1400)), (-41.17, -71.35, T0)])).at(-41.17, -71.35, T0)
    assert (short["status"], full["status"]) == ("insufficient_history", "not_recurrent")


# ---------------------------------------------------------------- emission point
def test_caulle_point_annotates_and_never_relabels():
    assert match_reference_volcano(*CAULLE) is None and match_emission_point(*CAULLE)[0].source_id == "HUMO-EP-001"
    here, away = classify_event_evidence(dets(fire(*CAULLE))), classify_event_evidence(dets(fire(-42.5, -71.5)))
    assert here.evidence_tier == away.evidence_tier == "probable_wildfire"
    assert "proximity_to_known_emission_point_requires_verification" in here.uncertainty_flags
    assert not any("emission_point" in f for f in away.uncertainty_flags)


# ---------------------------------------------------------------- wording
def test_every_tier_has_wording_and_unconfirmed_ones_do_not_claim_a_fire():
    assert set(LABELS_ES) == set(EvidenceTier.__args__)
    for tier in ("probable_wildfire", "suspected_wildfire"):
        assert "sin confirmar" in LABELS_ES[tier] and "probable" not in LABELS_ES[tier].lower()


def test_hectares_only_from_valid_supporting_sources():
    # Complete records since swarm RT-17: the first version of this test accepted a document nobody had verified.
    base = {"record_id": "r", "source_agency": "SNMF", "verified_at_utc": T0, "source_url": "https://example.org/r"}
    s2 = base | {"evidence_type": "sentinel2_dnbr", "stance": "supports", "s2_scar_observed": True, "observation_status": "burn_scar_detected", "s2_burned_area_ha": 12.0, "evidence_domain": "satellite"}
    doc = base | {"evidence_type": "report", "stance": "supports", "evidence_domain": "documentary", "phenomenon_label": "wildfire", "reported_burned_ha": 40.0, "verification_class": "verified_primary_source",
                  "archive_sha256": "a" * 64, "temporal_match": True, "spatial_match": True}
    area = lambda *e: describe_event("probable_wildfire", [], e)["burned_area"]
    assert area() == area(s2 | {"observation_status": None}) == area(doc | {"stance": "unverified"}) == area(s2 | {"superseded_by_record_id": "x"}) == [NO_AREA_ES]
    assert "12.0 ha" in area(s2, doc)[0] and "SNMF" in area(s2, doc)[1]


def test_event_card_end_to_end_and_history_survives_new_evidence(tmp_path):
    pipe = HumoPipeline(Settings(database_url=f"sqlite:///{tmp_path / 'h.db'}", data_dir=tmp_path))
    past = [(*CAULLE, T0 - timedelta(days=k)) for k in (60, 120, 200)]
    pipe._process_normalized_batch(dets(past + fire(*CAULLE)), "historical_backfill", ["VIIRS_SNPP_SP"], "0,0,1,1")
    eid = max(pipe.repo.load_all_events(), key=lambda e: e.first_seen_utc).event_id
    card = pipe.repo.explain_event(eid)["plain_language_es"]
    assert card["label"] == LABELS_ES["probable_wildfire"] and card["burned_area"] == [NO_AREA_ES] and len(card["warnings"]) == 2
    pipe.repo.attach_external_evidence(eid, [ExternalEvidenceRecord(source_agency="X", record_id="1", evidence_type="press", verified_at_utc=T0)])
    after = pipe.repo.explain_event(eid)
    assert after["classification_rationale"]["site_history"]["status"] == "recurrent" and after["plain_language_es"]["warnings"] == card["warnings"]
    assert "43 de 118" in pipe.repo.get_status_summary()["coverage_note_es"]


# ---------------------------------------------------------------- backup
def test_backup_round_trip_never_overwrites(tmp_path):
    src, dst, new = tmp_path / "src", tmp_path / "bk", tmp_path / "new"
    (src / "data/raw").mkdir(parents=True)
    (src / "data/raw/ñandú.csv").write_text("a", encoding="utf-8")
    (src / "data/in_git.csv").write_text("b")
    (src / "data/.env").write_text("SECRET")
    m = crear(src, dst, en_git={"data/in_git.csv"})
    assert list(m["archivos"]) == ["data/raw/ñandú.csv"] and verificar(dst) == []
    with pytest.raises(FileExistsError):
        crear(src, dst, en_git=set())
    assert restaurar(dst, new) == (1, 0) and restaurar(dst, new) == (0, 1)
    with pytest.raises(ValueError):
        crear(src, src / "copia", en_git=set())
    bad = json.loads((dst / "MANIFIESTO.json").read_text(encoding="utf-8"))
    for r in ("../fuera.txt", "data/../../fuera.txt", str(tmp_path / "fuera.txt"), ".env"):
        (dst / "malo").mkdir(exist_ok=True)
        (dst / "malo/MANIFIESTO.json").write_text(json.dumps(bad | {"archivos": {r: {"bytes": 1, "sha256": "x"}}}), encoding="utf-8")
        with pytest.raises(ValueError):
            restaurar(dst / "malo", new)
    (dst / "data/raw/ñandú.csv").write_text("changed", encoding="utf-8")
    assert verificar(dst) == ["alterado: data/raw/ñandú.csv"]
