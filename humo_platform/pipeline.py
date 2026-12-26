"""End-to-end orchestration pipeline for HUMO Phase 1.1 (historical reconstruction & incremental ingestion)."""
from __future__ import annotations

import glob
import json
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator, Optional

from humo_platform.config import Settings
from humo_platform.engine.associator import associate_detections
from humo_platform.ingestion.bronze import BronzeStore
from humo_platform.ingestion.deduplicator import deduplicate_and_reconcile
from humo_platform.ingestion.firms_client import FirmsClient
from humo_platform.ingestion.firms_csv import parse_firms_csv
from humo_platform.ingestion.normalizer import legacy_uid, normalize_firms_dataframe, reread_satellite
from humo_platform.logging_utils import get_logger, redact_text
from humo_platform.models.evidence_family import HELD_KEY, SPLIT_KEY
from humo_platform.models.domain import DetectionRecord, IngestionRunRecord
from humo_platform.storage.geoparquet import export_versioned_geoparquet
from humo_platform.storage.repository import EventRepository
from humo_platform.time_utils import ensure_utc


def _orm_to_domain_detection(d) -> DetectionRecord:
    return DetectionRecord(
        detection_uid=d.detection_uid,
        run_id=d.run_id,
        source_product=d.source_product,
        sensor_family=d.sensor_family,
        satellite=d.satellite,
        instrument=d.instrument,
        processing_tier=d.processing_tier,
        version=d.version,
        latitude=d.latitude,
        longitude=d.longitude,
        acq_date=d.acq_date,
        acq_time_hhmm=d.acq_time_hhmm,
        acq_datetime_utc=ensure_utc(d.acq_datetime_utc),
        acq_datetime_local=d.acq_datetime_local,
        brightness_primary_k=d.brightness_primary_k,
        brightness_secondary_k=d.brightness_secondary_k,
        frp_mw=d.frp_mw,
        scan_km=d.scan_km,
        track_km=d.track_km,
        footprint_radius_km=d.footprint_radius_km,
        daynight=d.daynight,
        confidence_raw=d.confidence_raw,
        confidence_tier=d.confidence_tier,
        firms_type=d.firms_type,
        source_class=d.source_class,
        superseded_by=d.superseded_by,
        raw_file_or_url=d.raw_file_or_url,
        raw_metadata_json=d.raw_metadata_json,
        ingested_at_utc=ensure_utc(d.ingested_at_utc),
    )


def _state(e) -> tuple:
    """What a snapshot keeps, plus identity and engine: if this is equal, the event did not change."""
    return (e.lifecycle_status, e.evidence_tier, e.external_confirmation_status, e.canonical_event_id, e.detection_count,
            e.active_detection_count, e.frp_total_mw, e.thermal_envelope_km2, e.engine_version)


class HumoPipeline:
    """Coordinates ingestion, deduplication, transactional association, and versioned GeoParquet export."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.secrets = [settings.firms_key] if settings.firms_key else []
        self.logger = get_logger("humo_platform.pipeline", secrets=self.secrets)
        self.repo = EventRepository(settings.database_url)
        self.repo.init_schema()

    def _start_run(self, mode: str, sources: list[str], bbox: str) -> str:
        now = datetime.now(timezone.utc)
        run_id = f"RUN-{now.strftime('%Y%m%dT%H%M%SZ')}-{uuid.uuid4().hex[:8]}"
        self.repo.start_run(
            IngestionRunRecord(
                run_id=run_id,
                started_at_utc=now,
                status="running",
                mode=mode,  # type: ignore[arg-type]
                sources_json=json.dumps(sources),
                bbox=bbox,
                engine_version=self.settings.engine_version,
                config_hash=self.settings.config_hash(),
            )
        )
        return run_id

    def _fail_run(self, run_id: str, exc: BaseException, fetched: int = 0, inserted: int = 0, updated: int = 0, superseded: int = 0) -> None:
        self.repo.finish_run(
            run_id=run_id,
            status="failed",
            records_fetched=fetched,
            records_inserted=inserted,
            records_updated=updated,
            records_deduplicated=0,
            records_superseded=superseded,
            error_message=redact_text(str(exc) or type(exc).__name__, self.secrets)[:500],
        )
        self.logger.error("Pipeline run failed", exc_info=True)

    @contextmanager
    def _reading(self, mode: str, sources: list[str], bbox: str) -> Iterator[None]:
        """An input that cannot be obtained or read is a failed run in the database, not silence."""
        try:
            yield
        except Exception as exc:
            self._fail_run(self._start_run(mode, sources, bbox), exc)
            raise

    def _process_normalized_batch(
        self,
        incoming: list[DetectionRecord],
        mode: str,
        sources: list[str],
        bbox: str,
        export_version: Optional[str] = None,
        overwrite_export: bool = False,
        rejected: Optional[list[str]] = None,
    ) -> dict:
        run_id = self._start_run(mode, sources, bbox)
        inserted = updated = superseded = 0  # what is already in the database if something fails later
        note = f"{len(rejected)} rows rejected: {'; '.join(rejected[:3])}"[:500] if rejected else None

        try:
            if rejected and not incoming:
                raise ValueError(f"No usable row. {note}")
            for rec in incoming:
                rec.run_id = run_id
                rec.raw_file_or_url = redact_text(rec.raw_file_or_url, self.secrets)
            existing_map = self.repo.get_existing_detections_map()
            existing_uids = set(existing_map.keys())
            for rec in incoming:
                if (old := legacy_uid(rec)) in existing_uids:
                    rec.detection_uid = old  # the same pixel, stored under another satellite: corrected, not added again
            # Rows stored when code 1 was read as Suomi NPP are corrected first, so that NRT and SP pixels pair in this same run.
            reread = {d.detection_uid: d.model_copy(update={"run_id": run_id}) for x in existing_map.values() if (d := reread_satellite(_orm_to_domain_detection(x)))}
            active_nrt = [reread.get(d.detection_uid) or _orm_to_domain_detection(d) for d in self.repo.get_active_nrt_detections()]
            active_sp = [reread.get(d.detection_uid) or _orm_to_domain_detection(d) for d in self.repo.get_active_sp_detections()]

            dedup = deduplicate_and_reconcile(
                incoming=incoming,
                existing_uids=existing_uids,
                active_nrt_existing=active_nrt,
                active_sp_existing=active_sp,
                existing_records_by_uid=existing_map,
                time_tol_sec=self.settings.nrt_sp_time_tol_sec,
                dist_tol_km=self.settings.nrt_sp_dist_tol_km,
                modis_dist_tol_km=self.settings.nrt_sp_modis_dist_tol_km,
            )

            provider_updates = [*(d for uid, d in reread.items() if uid not in {r.detection_uid for r in dedup.provider_updates}), *dedup.provider_updates]
            for rec in provider_updates:
                if (d := reread.get(rec.detection_uid)) is not None:
                    rec.source_product = d.source_product

            # Construct the combined detection list in memory (reflecting unique_new, provider_updates,
            # and NRT->SP supersessions) so association + RT-02 validation run BEFORE any DB write.
            combined_by_uid: dict[str, DetectionRecord] = {
                uid: _orm_to_domain_detection(d) for uid, d in existing_map.items()
            }
            for rec in provider_updates:
                existing_det = combined_by_uid.get(rec.detection_uid)
                if existing_det is not None:
                    combined_by_uid[rec.detection_uid] = existing_det.model_copy(
                        update={
                            "satellite": rec.satellite,
                            "source_product": rec.source_product if rec.detection_uid in reread else existing_det.source_product,
                            "frp_mw": rec.frp_mw,
                            "confidence_raw": rec.confidence_raw,
                            "confidence_tier": rec.confidence_tier,
                            "firms_type": rec.firms_type,
                            "source_class": rec.source_class,
                            "version": rec.version,
                            "brightness_primary_k": rec.brightness_primary_k,
                            "brightness_secondary_k": rec.brightness_secondary_k,
                        }
                    )
            for rec in dedup.unique_new:
                combined_by_uid[rec.detection_uid] = rec.model_copy()
            for nrt_uid, sp_uid in dedup.nrt_superseded_pairs:
                nrt_rec = combined_by_uid.get(nrt_uid)
                if nrt_rec is not None and nrt_rec.superseded_by is None:
                    nrt_rec.superseded_by = sp_uid

            all_det = sorted(
                combined_by_uid.values(),
                key=lambda d: (
                    ensure_utc(d.acq_datetime_utc),
                    0 if d.processing_tier == "SP" else 1,
                    d.detection_uid,
                ),
            )
            existing_links = self.repo.load_all_links()
            existing_merges = self.repo.load_all_merges()
            external_evidence_by_event = self.repo.load_external_evidence_by_event()
            stored_events = self.repo.load_all_events()
            existing_events = {
                e.event_id: {
                    "canonical_event_id": e.canonical_event_id,
                    "split_from": (why := json.loads(e.classification_rationale_json or "{}")).get(SPLIT_KEY),
                    "held_detections": why.get(HELD_KEY),
                    "event_uuid": e.event_uuid,
                    "first_seen_utc": ensure_utc(e.first_seen_utc),
                    "last_seen_utc": ensure_utc(e.last_seen_utc),
                    "centroid_lat": e.centroid_lat,
                    "centroid_lon": e.centroid_lon,
                    "pre_merge_detection_count": e.pre_merge_detection_count or e.detection_count,
                    "pre_merge_frp_total_mw": e.pre_merge_frp_total_mw if e.pre_merge_frp_total_mw is not None else e.frp_total_mw,
                }
                for e in stored_events
            }

            assoc = associate_detections(
                all_detections_ordered=all_det,
                existing_links=existing_links,
                existing_events_meta=existing_events,
                external_evidence_by_event=external_evidence_by_event,
                existing_merges=existing_merges,
                base_assoc_km=self.settings.base_assoc_km,
                max_gap_hours=self.settings.max_gap_hours,
                overpass_gap_minutes=self.settings.overpass_gap_minutes,
                cooling_hours=self.settings.cooling_hours,
                close_hours=self.settings.close_hours,
                engine_version=self.settings.engine_version,
                # New data: the clock is now, so an old fire does not stay active for want of detections. A historical file:
                # the end of the archive, because nothing is known after it, unless the database already has newer runs.
                reference_now_utc=None if mode == "historical_backfill" and not self.repo.has_live_ingestion() else datetime.now(timezone.utc),
            )

            if dedup.conflicting_duplicates:
                conflict = f"{dedup.conflicting_duplicates} detections came with different values in the same input: the last one was kept"
                note = "; ".join(x for x in (note, conflict) if x)[:500]
            self.repo.validate_reconciliation_batch(assoc.events, assoc.links)

            inserted = self.repo.insert_detections_idempotent(dedup.unique_new)
            updated = self.repo.apply_provider_updates(provider_updates)
            superseded = self.repo.mark_nrt_superseded(dedup.nrt_superseded_pairs)

            # No snapshots for a rerun that changes nothing. A change of parameters or a run that heals an interrupted one also rewrites events without new rows.
            stored = {e.event_id: _state(e) for e in stored_events}
            rewritten = any(stored.get(e.event_id) != _state(e) for e in assoc.events)
            state_changed = bool(inserted or updated or superseded or rewritten or not self.repo.has_any_snapshots())
            self.repo.reconcile_events_transactional(
                events=assoc.events,
                links=assoc.links,
                merges=assoc.merges,
                run_id=run_id,
                write_snapshots=state_changed,
            )

            self.repo.finish_run(
                run_id=run_id,
                status="completed",
                records_fetched=len(incoming),
                records_inserted=inserted,
                records_updated=updated,
                records_deduplicated=dedup.exact_duplicates_dropped,
                records_superseded=superseded,
                error_message=note,
            )
        except BaseException as exc:  # Ctrl+C too: a run must not stay as running for ever
            self._fail_run(run_id, exc, len(incoming), inserted, updated, superseded)
            raise

        export_dir = None
        if export_version:
            try:
                export_dir = export_versioned_geoparquet(
                    base_derived_dir=self.settings.derived_dir,
                    version_tag=export_version,
                    detections=all_det,
                    events=assoc.events,
                    links=assoc.links,
                    merges=assoc.merges,
                    engine_version=self.settings.engine_version,
                    config_hash=self.settings.config_hash(),
                    overwrite=overwrite_export,
                )
            except Exception as exc:
                # The rows are committed: the run stays completed, with its counts, and says what is missing.
                message = "; ".join(x for x in (note, f"export failed: {redact_text(str(exc), self.secrets)}") if x)
                self.repo.finish_run(run_id=run_id, status="completed", records_fetched=len(incoming), records_inserted=inserted, records_updated=updated,
                                     records_deduplicated=dedup.exact_duplicates_dropped, records_superseded=superseded, error_message=message[:500])
                self.logger.error("Export failed after the run was stored", exc_info=True)
                raise

        summary = {
            "run_id": run_id,
            "mode": mode,
            "records_fetched": len(incoming),
            "records_inserted": inserted,
            "records_updated": updated,
            "records_deduplicated": dedup.exact_duplicates_dropped,
            "records_superseded_nrt": superseded,
            "records_rejected": len(rejected or ()),
            "conflicting_duplicates": dedup.conflicting_duplicates,
            "events_total": len(assoc.events),
            "events_canonical": sum(1 for e in assoc.events if e.lifecycle_status != "merged"),
            "merges_total": len(assoc.merges),
            "export_dir": str(export_dir) if export_dir else None,
        }
        self.logger.info("Pipeline run completed", extra={"extra_fields": summary})
        return summary

    def reconstruct_history(
        self,
        raw_glob: str = "data/raw/firms_crudo_sp*.csv",
        export_version: Optional[str] = "1.3.2",
        overwrite_export: bool = False,
    ) -> dict:
        """Read-only ingestion of historical FIRMS CSVs into persistent PostGIS/SQLite + GeoParquet."""
        # The last version read of a detection counts: files go in the order they were written, not in that of their names.
        paths = sorted(glob.glob(raw_glob), key=lambda p: (Path(p).stat().st_mtime_ns, p))
        if not paths:
            raise FileNotFoundError(f"No historical FIRMS CSVs matched: {raw_glob}")

        all_records: list[DetectionRecord] = []
        observed_sources: set[str] = set()
        rejected: list[str] = []
        with self._reading("historical_backfill", [], self.settings.bbox):
            for p in paths:
                bad: list[str] = []
                recs = normalize_firms_dataframe(
                    df=parse_firms_csv(Path(p).read_bytes(), what=Path(p).name),
                    run_id="pending",
                    raw_file_or_url=p,
                    source_product=None,  # Infer per row from CSV satellite/instrument/version
                    local_tz_offset_hours=self.settings.local_tz_offset_hours,
                    rejected=bad,
                )
                rejected += [f"{Path(p).name} {b}" for b in bad]
                observed_sources.update(r.source_product for r in recs)
                all_records.extend(recs)

        return self._process_normalized_batch(
            incoming=all_records,
            mode="historical_backfill",
            sources=sorted(observed_sources) or ["VIIRS_SNPP_SP"],
            bbox=self.settings.bbox,
            export_version=export_version,
            overwrite_export=overwrite_export,
            rejected=rejected,
        )

    def ingest_from_firms(
        self,
        start_date: str,
        end_date: str,
        sources: Optional[list[str]] = None,
        bbox: Optional[str] = None,
        save_raw_subdir: Optional[str] = None,
        export_version: Optional[str] = None,
        overwrite_export: bool = False,
        mode: str = "incremental",
    ) -> dict:
        """Fetch detections from NASA FIRMS multisensor API and run incremental association."""
        if not self.settings.firms_key:
            raise ValueError("FIRMS_KEY is missing. Set FIRMS_KEY or HUMO_FIRMS_KEY in environment.")
        src_list = sources or self.settings.sources_list
        use_bbox = bbox or self.settings.bbox
        raw_dir = (self.settings.raw_dir / save_raw_subdir) if save_raw_subdir else None

        client = FirmsClient(
            api_key=self.settings.firms_key,
            max_days_per_call=self.settings.firms_max_days_per_call,
            pause_sec=self.settings.firms_request_pause_sec,
            store=BronzeStore(self.settings.raw_dir / "bronze", secrets=self.secrets),  # exact bytes, before anything is derived
        )
        all_records: list[DetectionRecord] = []
        rejected: list[str] = []
        with self._reading(mode, src_list, use_bbox):
            fetched = client.fetch_range(
                sources=src_list,
                bbox=use_bbox,
                start_date=start_date,
                end_date=end_date,
                raw_save_dir=raw_dir,
            )
            for source, df, origin_ref in fetched:
                if df.empty:
                    continue
                bad: list[str] = []
                recs = normalize_firms_dataframe(
                    df=df,
                    run_id="pending",
                    raw_file_or_url=origin_ref,
                    source_product=source,
                    local_tz_offset_hours=self.settings.local_tz_offset_hours,
                    rejected=bad,
                )
                rejected += [f"{source} {b}" for b in bad]
                all_records.extend(recs)

        return self._process_normalized_batch(
            incoming=all_records,
            mode=mode,
            sources=src_list,
            bbox=use_bbox,
            export_version=export_version,
            overwrite_export=overwrite_export,
            rejected=rejected,
        )
