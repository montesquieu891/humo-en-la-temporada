"""Idempotent relational and spatial persistence repository (PostgreSQL+PostGIS and SQLite)."""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from geoalchemy2 import WKTElement
from sqlalchemy import create_engine, func, select, text
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import sessionmaker

from humo_platform.engine.classifier import classify_event_evidence, tier_from_assessment
from humo_platform.engine.evidence_policy import assess_external_evidence
from humo_platform.engine.product_text import COVERAGE_NOTE_ES, LABELS_ES, describe_event
from humo_platform.models.domain import (
    DetectionRecord,
    EventDetectionLinkRecord,
    EventMergeRecord,
    ExternalEvidenceRecord,
    FireEventRecord,
    IngestionRunRecord,
)
from humo_platform.models.orm import (
    Base,
    DetectionORM,
    EventDetectionLinkORM,
    EventMergeORM,
    EventSnapshotORM,
    ExternalEvidenceHistoryORM,
    ExternalEvidenceORM,
    FireEventORM,
    IngestionRunORM,
)
from humo_platform.time_utils import ensure_utc

TRACKED_PROVIDER_FIELDS: tuple[str, ...] = (
    "frp_mw",
    "confidence_raw",
    "confidence_tier",
    "firms_type",
    "source_class",
    "version",
    "brightness_primary_k",
    "brightness_secondary_k",
)


def _evidence_record(row: ExternalEvidenceORM) -> ExternalEvidenceRecord:
    values = {name: getattr(row, name) for name in ExternalEvidenceRecord.model_fields}
    for name in ("verified_at_utc", "consulted_at_utc"):
        if values[name] is not None:
            values[name] = ensure_utc(values[name])
    return ExternalEvidenceRecord(**values)


def compute_evidence_id(event_id: str, source_agency: str, record_id: str, evidence_type: str) -> str:
    key = f"{event_id.strip()}|{source_agency.strip()}|{record_id.strip()}|{evidence_type.strip()}"
    return hashlib.sha256(key.encode("utf-8")).hexdigest()[:24]


def reconstruct_detection_state(raw_metadata_json: str, revision_index: int = 0) -> dict:
    """Reconstruct tracked detection attributes at original state (0) or after N provider revisions."""
    meta = json.loads(raw_metadata_json or "{}")
    orig = meta.get("original_state")
    history = list(meta.get("revision_history", []))
    if not orig:
        return {"revision_index": 0, "total_revisions": 0, "values": {}, "has_revisions": False}
    state = dict(orig.get("values", {}))
    upto = len(history) if revision_index < 0 else min(revision_index, len(history))
    for rev in history[:upto]:
        for field_name, delta in rev.get("changes", {}).items():
            state[field_name] = delta.get("new")
    return {
        "revision_index": upto,
        "total_revisions": len(history),
        "values": state,
        "has_revisions": True,
    }


class EventRepository:
    """Handles idempotent persistence and transactional reconciliation of detections, events, links, and merges."""

    def __init__(self, database_url: str) -> None:
        self.database_url = database_url
        if database_url.startswith("sqlite:///"):
            db_path = Path(database_url.replace("sqlite:///", "", 1))
            if str(db_path) != ":memory:":
                db_path.parent.mkdir(parents=True, exist_ok=True)
        self.engine = create_engine(database_url, future=True)
        self.is_postgres = self.engine.dialect.name == "postgresql"
        self.SessionLocal = sessionmaker(bind=self.engine, expire_on_commit=False, future=True)

    def init_schema(self) -> None:
        """Create PostGIS extension (if PostgreSQL) and ensure all tables and GiST indexes exist."""
        if self.is_postgres:
            with self.engine.begin() as conn:
                conn.execute(text("CREATE EXTENSION IF NOT EXISTS postgis"))
        Base.metadata.create_all(self.engine)

    def _geom(self, wkt: str):
        return WKTElement(wkt, srid=4326) if self.is_postgres else wkt

    def _upsert_stmt(self, table):
        return pg_insert(table) if self.is_postgres else sqlite_insert(table)

    # ------------------------------------------------------------------ runs
    def start_run(self, run: IngestionRunRecord) -> None:
        with self.SessionLocal.begin() as session:
            session.add(IngestionRunORM(**run.model_dump()))

    def finish_run(
        self,
        run_id: str,
        status: str,
        records_fetched: int,
        records_inserted: int,
        records_deduplicated: int,
        records_superseded: int,
        records_updated: int = 0,
        error_message: Optional[str] = None,
    ) -> None:
        with self.SessionLocal.begin() as session:
            row = session.get(IngestionRunORM, run_id)
            if row:
                row.finished_at_utc = datetime.now(timezone.utc)
                row.status = status
                row.records_fetched = records_fetched
                row.records_inserted = records_inserted
                row.records_updated = records_updated
                row.records_deduplicated = records_deduplicated
                row.records_superseded = records_superseded
                row.error_message = error_message

    # ------------------------------------------------------------------ detections
    def get_existing_detection_uids(self) -> set[str]:
        with self.SessionLocal() as session:
            return set(session.scalars(select(DetectionORM.detection_uid)).all())

    def get_existing_detections_map(self) -> dict[str, DetectionORM]:
        with self.SessionLocal() as session:
            rows = session.scalars(select(DetectionORM)).all()
            return {r.detection_uid: r for r in rows}

    def get_active_nrt_detections(self) -> list[DetectionORM]:
        with self.SessionLocal() as session:
            stmt = select(DetectionORM).where(
                DetectionORM.processing_tier == "NRT",
                DetectionORM.superseded_by.is_(None),
            )
            return list(session.scalars(stmt).all())

    def get_active_sp_detections(self) -> list[DetectionORM]:
        with self.SessionLocal() as session:
            stmt = select(DetectionORM).where(
                DetectionORM.processing_tier == "SP",
                DetectionORM.superseded_by.is_(None),
            )
            return list(session.scalars(stmt).all())

    def insert_detections_idempotent(self, detections: list[DetectionRecord]) -> int:
        if not detections:
            return 0
        batch_size = 500
        with self.SessionLocal.begin() as session:
            before_count = session.scalar(select(func.count()).select_from(DetectionORM)) or 0
            for i in range(0, len(detections), batch_size):
                chunk = detections[i : i + batch_size]
                rows = []
                for d in chunk:
                    payload = d.model_dump()
                    payload["geom"] = self._geom(f"POINT({d.longitude} {d.latitude})")
                    rows.append(payload)
                stmt = self._upsert_stmt(DetectionORM.__table__).values(rows)
                stmt = stmt.on_conflict_do_nothing(index_elements=["detection_uid"])
                session.execute(stmt)
            after_count = session.scalar(select(func.count()).select_from(DetectionORM)) or 0
        return int(after_count - before_count)

    def apply_provider_updates(self, updates: list[DetectionRecord]) -> int:
        """Apply controlled provider attribute corrections preserving full revision_history in raw_metadata_json."""
        if not updates:
            return 0
        count = 0
        with self.SessionLocal.begin() as session:
            for rec in updates:
                row = session.get(DetectionORM, rec.detection_uid)
                if row is None:
                    continue
                changes: dict[str, dict[str, object]] = {}
                for field_name in TRACKED_PROVIDER_FIELDS:
                    old_val = getattr(row, field_name)
                    new_val = getattr(rec, field_name)
                    if field_name in {"brightness_primary_k", "brightness_secondary_k"}:
                        if (old_val is None) != (new_val is None) or (
                            old_val is not None and abs(float(new_val) - float(old_val)) > 1e-4
                        ):
                            changes[field_name] = {"previous": old_val, "new": new_val}
                    elif old_val != new_val:
                        changes[field_name] = {"previous": old_val, "new": new_val}
                if not changes:
                    continue

                old_meta = json.loads(row.raw_metadata_json or "{}")
                new_meta = json.loads(rec.raw_metadata_json or "{}")
                if "original_state" not in old_meta:
                    old_meta["original_state"] = {
                        "recorded_from_run_id": row.run_id,
                        "source_product": row.source_product,
                        "source_file_or_url": row.raw_file_or_url,
                        "ingested_at_utc": ensure_utc(row.ingested_at_utc).isoformat(),
                        "values": {f: getattr(row, f) for f in TRACKED_PROVIDER_FIELDS},
                    }
                history = list(old_meta.get("revision_history", []))
                history.append(
                    {
                        "revision_number": len(history) + 1,
                        "received_at_utc": ensure_utc(rec.ingested_at_utc).isoformat(),
                        "run_id": rec.run_id,
                        "source_product": rec.source_product,
                        "source_file_or_url": rec.raw_file_or_url,
                        "changes": changes,
                    }
                )
                merged_meta = dict(old_meta)
                for k, v in new_meta.items():
                    if k not in {"original_state", "revision_history"}:
                        merged_meta[k] = v
                merged_meta["original_state"] = old_meta["original_state"]
                merged_meta["revision_history"] = history

                row.frp_mw = rec.frp_mw
                row.confidence_raw = rec.confidence_raw
                row.confidence_tier = rec.confidence_tier
                row.firms_type = rec.firms_type
                row.source_class = rec.source_class
                row.version = rec.version
                row.brightness_primary_k = rec.brightness_primary_k
                row.brightness_secondary_k = rec.brightness_secondary_k
                row.raw_metadata_json = json.dumps(merged_meta, sort_keys=True)
                count += 1
        return count

    def mark_nrt_superseded(self, updates: list[tuple[str, str]]) -> int:
        """Mark NRT detections as superseded_by the matching SP detection_uid."""
        if not updates:
            return 0
        count = 0
        with self.SessionLocal.begin() as session:
            for nrt_uid, sp_uid in updates:
                row = session.get(DetectionORM, nrt_uid)
                if row and row.superseded_by is None:
                    row.superseded_by = sp_uid
                    count += 1
        return count

    def load_all_detections_ordered(self) -> list[DetectionORM]:
        with self.SessionLocal() as session:
            stmt = select(DetectionORM).order_by(
                DetectionORM.acq_datetime_utc.asc(),
                DetectionORM.processing_tier.desc(),
                DetectionORM.detection_uid.asc(),
            )
            return list(session.scalars(stmt).all())

    def load_all_links(self) -> dict[str, EventDetectionLinkORM]:
        with self.SessionLocal() as session:
            rows = session.scalars(select(EventDetectionLinkORM)).all()
            return {r.detection_uid: r for r in rows}

    def load_all_events(self) -> list[FireEventORM]:
        with self.SessionLocal() as session:
            return list(
                session.scalars(select(FireEventORM).order_by(FireEventORM.first_seen_utc.asc())).all()
            )

    def load_all_merges(self) -> list[EventMergeORM]:
        with self.SessionLocal() as session:
            return list(
                session.scalars(select(EventMergeORM).order_by(EventMergeORM.merged_at_utc.asc())).all()
            )

    def has_any_snapshots(self) -> bool:
        with self.SessionLocal() as session:
            cnt = session.scalar(select(func.count()).select_from(EventSnapshotORM)) or 0
            return cnt > 0

    # ------------------------------------------------------------------ external evidence
    def load_external_evidence_by_event(self) -> dict[str, list[ExternalEvidenceRecord]]:
        with self.SessionLocal() as session:
            rows = session.scalars(select(ExternalEvidenceORM).order_by(ExternalEvidenceORM.verified_at_utc.asc())).all()
            out: dict[str, list[ExternalEvidenceRecord]] = {}
            for r in rows:
                out.setdefault(r.event_id, []).append(_evidence_record(r))
            return out

    def attach_external_evidence(
        self,
        event_id: str,
        records: list[ExternalEvidenceRecord],
        overpass_gap_minutes: float = 30.0,
    ) -> dict:
        """Idempotently attach external evidence to a persisted event and re-evaluate its evidence_tier."""
        if not records:
            raise ValueError("At least one ExternalEvidenceRecord is required.")
        now = datetime.now(timezone.utc)
        with self.SessionLocal.begin() as session:
            ev = session.get(FireEventORM, event_id)
            if ev is None:
                raise KeyError(f"Event not found: {event_id}")

            history_ids = []
            for rec in records:
                ev_id = compute_evidence_id(event_id, rec.source_agency, rec.record_id, rec.evidence_type)
                body = rec.model_dump()
                payload = {"evidence_id": ev_id, "event_id": event_id, **body, "created_at_utc": now}
                stmt = self._upsert_stmt(ExternalEvidenceORM.__table__).values(payload)
                update_cols = {k: getattr(stmt.excluded, k) for k in payload if k not in {"evidence_id", "created_at_utc"}}
                stmt = stmt.on_conflict_do_update(index_elements=["evidence_id"], set_=update_cols)
                session.execute(stmt)

                # The upsert replaces the current version; the history table keeps every distinct one.
                body_json = json.dumps(rec.model_dump(mode="json"), sort_keys=True, ensure_ascii=False)
                hist_id = hashlib.sha256(f"{ev_id}|{body_json}".encode("utf-8")).hexdigest()[:32]
                history_ids.append(hist_id)
                hstmt = self._upsert_stmt(ExternalEvidenceHistoryORM.__table__).values(
                    history_id=hist_id, evidence_id=ev_id, event_id=event_id, recorded_at_utc=now, payload_json=body_json, resulting_status=None
                )
                session.execute(hstmt.on_conflict_do_nothing(index_elements=["history_id"]))

            all_ext_rows = session.scalars(
                select(ExternalEvidenceORM)
                .where(ExternalEvidenceORM.event_id == event_id)
                .order_by(ExternalEvidenceORM.verified_at_utc.asc(), ExternalEvidenceORM.evidence_id.asc())
                .execution_options(populate_existing=True)
            ).all()
            all_ext = [_evidence_record(r) for r in all_ext_rows]

            links = session.scalars(
                select(EventDetectionLinkORM).where(EventDetectionLinkORM.current_event_id == event_id)
            ).all()
            uids = [l.detection_uid for l in links]
            dets = (
                session.scalars(select(DetectionORM).where(DetectionORM.detection_uid.in_(uids))).all()
                if uids
                else []
            )
            if dets:
                active_dets = [d for d in dets if d.superseded_by is None]
                eval_dets = active_dets if active_dets else dets
                # Site history needs the whole archive: keep the one computed when the event was associated.
                site_history = json.loads(ev.classification_rationale_json or "{}").get("site_history")
                cls = classify_event_evidence(eval_dets, external_evidence=all_ext, overpass_gap_minutes=overpass_gap_minutes, site_history=site_history)
                ev.evidence_tier = cls.evidence_tier
                ev.external_confirmation_status = cls.external_confirmation_status
                ev.uncertainty_flags_json = json.dumps(cls.uncertainty_flags)
                ev.corroboration_flags_json = json.dumps(cls.corroboration_flags)
                ev.classification_rationale_json = json.dumps(cls.classification_rationale)
            else:
                # Event without its detections: same policy as the classifier, no separate rule.
                assessment = assess_external_evidence(all_ext)
                ev.external_confirmation_status = assessment.status
                ev.evidence_tier = tier_from_assessment(assessment) or ev.evidence_tier
                rationale = json.loads(ev.classification_rationale_json or "{}")
                rationale["external_evidence_assessment"] = assessment.as_dict()
                ev.classification_rationale_json = json.dumps(rationale)
            for hist in session.scalars(
                select(ExternalEvidenceHistoryORM).where(
                    ExternalEvidenceHistoryORM.history_id.in_(history_ids), ExternalEvidenceHistoryORM.resulting_status.is_(None)
                )
            ):
                hist.resulting_status = ev.external_confirmation_status
            ev.external_evidence_json = json.dumps([e.model_dump(mode="json") for e in all_ext])
            ev.updated_at_utc = now
            return {
                "event_id": event_id,
                "evidence_count": len(all_ext),
                "evidence_tier": ev.evidence_tier,
                "external_confirmation_status": ev.external_confirmation_status,
            }

    # ------------------------------------------------------------------ transactional reconciliation
    def reconcile_events_transactional(
        self,
        events: list[FireEventRecord],
        links: list[EventDetectionLinkRecord],
        merges: list[EventMergeRecord],
        run_id: str,
        write_snapshots: bool = True,
    ) -> None:
        """Persist events, detection links, merges, and optional snapshots atomically in one transaction."""
        now = datetime.now(timezone.utc)
        with self.SessionLocal.begin() as session:
            for ev in events:
                payload = ev.model_dump()
                wkt_poly = payload.pop("thermal_envelope_wkt")
                payload["centroid_geom"] = self._geom(f"POINT({ev.centroid_lon} {ev.centroid_lat})")
                payload["thermal_envelope_geom"] = self._geom(wkt_poly)
                stmt = self._upsert_stmt(FireEventORM.__table__).values(payload)
                update_cols = {k: getattr(stmt.excluded, k) for k in payload if k != "event_id"}
                stmt = stmt.on_conflict_do_update(index_elements=["event_id"], set_=update_cols)
                session.execute(stmt)

            batch_size = 500
            for i in range(0, len(links), batch_size):
                chunk = links[i : i + batch_size]
                rows = [l.model_dump() for l in chunk]
                stmt = self._upsert_stmt(EventDetectionLinkORM.__table__).values(rows)
                stmt = stmt.on_conflict_do_update(
                    index_elements=["detection_uid"],
                    set_={
                        "current_event_id": stmt.excluded.current_event_id,
                        "association_distance_km": stmt.excluded.association_distance_km,
                        "time_since_prev_hours": stmt.excluded.time_since_prev_hours,
                        "association_reason": stmt.excluded.association_reason,
                    },
                )
                session.execute(stmt)

            if merges:
                rows = [m.model_dump() for m in merges]
                stmt = self._upsert_stmt(EventMergeORM.__table__).values(rows)
                stmt = stmt.on_conflict_do_nothing(index_elements=["merge_id"])
                session.execute(stmt)

            if write_snapshots and events:
                snap_rows = [
                    {
                        "snapshot_id": f"{run_id}:{ev.event_id}",
                        "event_id": ev.event_id,
                        "run_id": run_id,
                        "captured_at_utc": now,
                        "lifecycle_status": ev.lifecycle_status,
                        "evidence_tier": ev.evidence_tier,
                        "detection_count": ev.detection_count,
                        "frp_total_mw": ev.frp_total_mw,
                        "thermal_envelope_km2": ev.thermal_envelope_km2,
                    }
                    for ev in events
                ]
                for i in range(0, len(snap_rows), 500):
                    stmt = self._upsert_stmt(EventSnapshotORM.__table__).values(snap_rows[i : i + 500])
                    stmt = stmt.on_conflict_do_nothing(index_elements=["snapshot_id"])
                    session.execute(stmt)

    # Backwards-compatible helpers delegating to transactional logic
    def upsert_events(self, events: list[FireEventRecord]) -> None:
        self.reconcile_events_transactional(events, [], [], run_id="manual", write_snapshots=False)

    def upsert_links(self, links: list[EventDetectionLinkRecord]) -> None:
        self.reconcile_events_transactional([], links, [], run_id="manual", write_snapshots=False)

    def insert_merges_idempotent(self, merges: list[EventMergeRecord]) -> None:
        self.reconcile_events_transactional([], [], merges, run_id="manual", write_snapshots=False)

    # ------------------------------------------------------------------ inspection
    def get_status_summary(self) -> dict:
        with self.SessionLocal() as session:
            n_runs = session.scalar(select(func.count()).select_from(IngestionRunORM)) or 0
            n_det = session.scalar(select(func.count()).select_from(DetectionORM)) or 0
            n_sup = (
                session.scalar(
                    select(func.count()).select_from(DetectionORM).where(DetectionORM.superseded_by.is_not(None))
                )
                or 0
            )
            n_evt = session.scalar(select(func.count()).select_from(FireEventORM)) or 0
            n_canon = (
                session.scalar(
                    select(func.count()).select_from(FireEventORM).where(FireEventORM.lifecycle_status != "merged")
                )
                or 0
            )
            n_merges = session.scalar(select(func.count()).select_from(EventMergeORM)) or 0
            by_tier = dict(
                session.execute(
                    select(FireEventORM.evidence_tier, func.count())
                    .where(FireEventORM.lifecycle_status != "merged")
                    .group_by(FireEventORM.evidence_tier)
                ).all()
            )
            by_status = dict(
                session.execute(
                    select(FireEventORM.lifecycle_status, func.count()).group_by(FireEventORM.lifecycle_status)
                ).all()
            )
            return {
                "database_url_dialect": self.engine.dialect.name,
                "ingestion_runs": int(n_runs),
                "detections_total": int(n_det),
                "detections_superseded_nrt": int(n_sup),
                "fire_events_total": int(n_evt),
                "fire_events_canonical": int(n_canon),
                "event_merges_total": int(n_merges),
                "events_by_evidence_tier_canonical": by_tier,
                "events_by_lifecycle_status": by_status,
                "tier_labels_es": LABELS_ES,
                "coverage_note_es": COVERAGE_NOTE_ES,
            }

    def explain_event(self, event_id: str) -> Optional[dict]:
        with self.SessionLocal() as session:
            ev = session.get(FireEventORM, event_id)
            if not ev:
                return None
            if ev.lifecycle_status == "merged":
                links = session.scalars(
                    select(EventDetectionLinkORM).where(EventDetectionLinkORM.initial_event_id == event_id)
                ).all()
            else:
                links = session.scalars(
                    select(EventDetectionLinkORM).where(EventDetectionLinkORM.current_event_id == event_id)
                ).all()

            uids = [l.detection_uid for l in links]
            dets = (
                session.scalars(
                    select(DetectionORM)
                    .where(DetectionORM.detection_uid.in_(uids))
                    .order_by(DetectionORM.acq_datetime_utc.asc())
                ).all()
                if uids
                else []
            )
            merges_in = session.scalars(
                select(EventMergeORM).where(EventMergeORM.canonical_event_id == event_id)
            ).all()
            merges_out = session.scalars(
                select(EventMergeORM).where(EventMergeORM.merged_event_id == event_id)
            ).all()

            return {
                "event_id": ev.event_id,
                "event_uuid": ev.event_uuid,
                "plain_language_es": describe_event(
                    ev.evidence_tier,
                    json.loads(ev.uncertainty_flags_json),
                    json.loads(ev.external_evidence_json),
                    json.loads(ev.classification_rationale_json).get("site_history"),
                )
                if ev.lifecycle_status != "merged"
                else {"label": "Evento unido a otro: ver canonical_event_id"},
                "lifecycle_status": ev.lifecycle_status,
                "evidence_tier": ev.evidence_tier,
                "thermal_persistence_tier": ev.thermal_persistence_tier,
                "external_confirmation_status": ev.external_confirmation_status,
                "external_evidence": json.loads(ev.external_evidence_json),
                "canonical_event_id": ev.canonical_event_id,
                "timeline_utc": {
                    "first_seen": ev.first_seen_utc.isoformat(),
                    "last_seen": ev.last_seen_utc.isoformat(),
                    "duration_hours": round(ev.duration_hours, 2),
                },
                "observations": {
                    "detection_count": ev.detection_count,
                    "active_detection_count": ev.active_detection_count,
                    "pre_merge_detection_count": ev.pre_merge_detection_count,
                    "pre_merge_frp_total_mw": ev.pre_merge_frp_total_mw,
                    "overpass_count": ev.overpass_count,
                    "sensor_count": ev.sensor_count,
                    "sensors": json.loads(ev.sensors_json),
                    "nominal_high_count": ev.nominal_high_count,
                    "low_conf_count": ev.low_conf_count,
                    "frp_total_mw": round(ev.frp_total_mw, 2),
                    "frp_max_mw": round(ev.frp_max_mw, 2),
                    "frp_mean_mw": round(ev.frp_mean_mw, 2),
                    "frp_max_overpass_sum_mw": round(ev.frp_max_overpass_sum_mw, 2),
                },
                "spatial_evidence": {
                    "centroid_lat": round(ev.centroid_lat, 5),
                    "centroid_lon": round(ev.centroid_lon, 5),
                    "thermal_envelope_km2": round(ev.thermal_envelope_km2, 4),
                    "thermal_envelope_note": "Extent of satellite detections. NOT burned area; do not convert to hectares.",
                    "area_projection_epsg": ev.area_projection_epsg,
                    "geometry_semantics": ev.geometry_semantics,
                    "geometry_representation": ev.geometry_representation,
                    "nearest_reference_locality": ev.nearest_locality_name,
                    "nearest_reference_locality_km": round(ev.nearest_locality_km, 2)
                    if ev.nearest_locality_km is not None
                    else None,
                    "locality_proximity_note": "Geometric distance to reference center only; NOT smoke exposure or burned area.",
                },
                "classification_rationale": json.loads(ev.classification_rationale_json),
                "corroboration_flags": json.loads(ev.corroboration_flags_json),
                "what_remains_uncertain": json.loads(ev.uncertainty_flags_json),
                "how_it_was_linked": {
                    "association_reasons": {
                        r: sum(1 for l in links if l.association_reason == r)
                        for r in sorted({l.association_reason for l in links})
                    },
                    "merged_child_events": [m.merged_event_id for m in merges_in],
                    "merged_into": [m.canonical_event_id for m in merges_out],
                    "sample_detections": [
                        {
                            "detection_uid": d.detection_uid,
                            "acq_datetime_utc": d.acq_datetime_utc.isoformat(),
                            "source_product": d.source_product,
                            "satellite": d.satellite,
                            "frp_mw": d.frp_mw,
                            "confidence_tier": d.confidence_tier,
                            "source_class": d.source_class,
                        }
                        for d in dets[:5]
                    ],
                },
            }
