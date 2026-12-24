"""End-to-end orchestration pipeline for HUMO Phase 1.1 (historical reconstruction & incremental ingestion)."""
from __future__ import annotations

import glob
import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

import pandas as pd

from humo_platform.config import Settings
from humo_platform.engine.associator import associate_detections
from humo_platform.ingestion.deduplicator import deduplicate_and_reconcile
from humo_platform.ingestion.firms_client import FirmsClient
from humo_platform.ingestion.normalizer import normalize_firms_dataframe
from humo_platform.logging_utils import get_logger
from humo_platform.models.domain import DetectionRecord, IngestionRunRecord
from humo_platform.storage.geoparquet import export_versioned_geoparquet
from humo_platform.storage.repository import EventRepository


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
        acq_datetime_utc=d.acq_datetime_utc.replace(tzinfo=timezone.utc)
        if d.acq_datetime_utc.tzinfo is None
        else d.acq_datetime_utc,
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
        ingested_at_utc=d.ingested_at_utc.replace(tzinfo=timezone.utc)
        if d.ingested_at_utc.tzinfo is None
        else d.ingested_at_utc,
    )


class HumoPipeline:
    """Coordinates ingestion, deduplication, transactional association, and versioned GeoParquet export."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        secrets = [settings.firms_key] if settings.firms_key else []
        self.logger = get_logger("humo_platform.pipeline", secrets=secrets)
        self.repo = EventRepository(settings.database_url)
        self.repo.init_schema()

    def _process_normalized_batch(
        self,
        incoming: list[DetectionRecord],
        mode: str,
        sources: list[str],
        bbox: str,
        export_version: Optional[str] = None,
        overwrite_export: bool = False,
    ) -> dict:
        run_id = f"RUN-{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}-{uuid.uuid4().hex[:8]}"
        self.repo.start_run(
            IngestionRunRecord(
                run_id=run_id,
                started_at_utc=datetime.now(timezone.utc),
                status="running",
                mode=mode,  # type: ignore[arg-type]
                sources_json=json.dumps(sources),
                bbox=bbox,
                engine_version=self.settings.engine_version,
                config_hash=self.settings.config_hash(),
            )
        )

        for rec in incoming:
            rec.run_id = run_id

        try:
            existing_map = self.repo.get_existing_detections_map()
            existing_uids = set(existing_map.keys())
            active_nrt = self.repo.get_active_nrt_detections()
            active_sp = self.repo.get_active_sp_detections()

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

            inserted = self.repo.insert_detections_idempotent(dedup.unique_new)
            updated = self.repo.apply_provider_updates(dedup.provider_updates)
            superseded = self.repo.mark_nrt_superseded(dedup.nrt_superseded_pairs)

            all_orm = self.repo.load_all_detections_ordered()
            all_det = [_orm_to_domain_detection(d) for d in all_orm]
            existing_links = self.repo.load_all_links()
            existing_events = {
                e.event_id: {
                    "event_uuid": e.event_uuid,
                    "first_seen_utc": e.first_seen_utc.replace(tzinfo=timezone.utc)
                    if e.first_seen_utc.tzinfo is None
                    else e.first_seen_utc,
                    "last_seen_utc": e.last_seen_utc.replace(tzinfo=timezone.utc)
                    if e.last_seen_utc.tzinfo is None
                    else e.last_seen_utc,
                    "centroid_lat": e.centroid_lat,
                    "centroid_lon": e.centroid_lon,
                    "pre_merge_detection_count": e.pre_merge_detection_count or e.detection_count,
                    "pre_merge_frp_total_mw": e.pre_merge_frp_total_mw if e.pre_merge_frp_total_mw is not None else e.frp_total_mw,
                }
                for e in self.repo.load_all_events()
            }

            assoc = associate_detections(
                all_detections_ordered=all_det,
                existing_links=existing_links,
                existing_events_meta=existing_events,
                base_assoc_km=self.settings.base_assoc_km,
                max_gap_hours=self.settings.max_gap_hours,
                overpass_gap_minutes=self.settings.overpass_gap_minutes,
                cooling_hours=self.settings.cooling_hours,
                close_hours=self.settings.close_hours,
                engine_version=self.settings.engine_version,
            )

            # Avoid duplicate snapshot bloat on idempotent no-op re-runs
            state_changed = (inserted > 0) or (updated > 0) or (superseded > 0) or (not self.repo.has_any_snapshots())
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
            )

            export_dir = None
            if export_version:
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

            summary = {
                "run_id": run_id,
                "mode": mode,
                "records_fetched": len(incoming),
                "records_inserted": inserted,
                "records_updated": updated,
                "records_deduplicated": dedup.exact_duplicates_dropped,
                "records_superseded_nrt": superseded,
                "events_total": len(assoc.events),
                "events_canonical": sum(1 for e in assoc.events if e.lifecycle_status != "merged"),
                "merges_total": len(assoc.merges),
                "export_dir": str(export_dir) if export_dir else None,
            }
            self.logger.info("Pipeline run completed", extra={"extra_fields": summary})
            return summary
        except Exception as exc:
            self.repo.finish_run(
                run_id=run_id,
                status="failed",
                records_fetched=len(incoming),
                records_inserted=0,
                records_updated=0,
                records_deduplicated=0,
                records_superseded=0,
                error_message=str(exc)[:500],
            )
            self.logger.error("Pipeline run failed", exc_info=True)
            raise

    def reconstruct_history(
        self,
        raw_glob: str = "data/raw/firms_crudo_sp*.csv",
        export_version: Optional[str] = "1.1.0",
        overwrite_export: bool = False,
    ) -> dict:
        """Read-only ingestion of historical FIRMS CSVs into persistent PostGIS/SQLite + GeoParquet."""
        paths = sorted(glob.glob(raw_glob))
        if not paths:
            raise FileNotFoundError(f"No historical FIRMS CSVs matched: {raw_glob}")

        all_records: list[DetectionRecord] = []
        observed_sources: set[str] = set()
        for p in paths:
            df = pd.read_csv(p)
            recs = normalize_firms_dataframe(
                df=df,
                run_id="pending",
                raw_file_or_url=p,
                source_product=None,  # Infer per row from CSV satellite/instrument/version
                local_tz_offset_hours=self.settings.local_tz_offset_hours,
            )
            observed_sources.update(r.source_product for r in recs)
            all_records.extend(recs)

        return self._process_normalized_batch(
            incoming=all_records,
            mode="historical_backfill",
            sources=sorted(observed_sources) or ["VIIRS_SNPP_SP"],
            bbox=self.settings.bbox,
            export_version=export_version,
            overwrite_export=overwrite_export,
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
        )
        fetched = client.fetch_range(
            sources=src_list,
            bbox=use_bbox,
            start_date=start_date,
            end_date=end_date,
            raw_save_dir=raw_dir,
        )

        all_records: list[DetectionRecord] = []
        for source, df, origin_ref in fetched:
            if df.empty:
                continue
            recs = normalize_firms_dataframe(
                df=df,
                run_id="pending",
                raw_file_or_url=origin_ref,
                source_product=source,
                local_tz_offset_hours=self.settings.local_tz_offset_hours,
            )
            all_records.extend(recs)

        return self._process_normalized_batch(
            incoming=all_records,
            mode=mode,
            sources=src_list,
            bbox=use_bbox,
            export_version=export_version,
            overwrite_export=overwrite_export,
        )
