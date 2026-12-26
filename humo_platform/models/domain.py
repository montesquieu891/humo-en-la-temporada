"""Domain models (Pydantic v2) for HUMO Phase 1.1."""
from __future__ import annotations

from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator, model_validator

from humo_platform.time_utils import ensure_utc

ProcessingTier = Literal["SP", "NRT"]
ConfidenceTier = Literal["low", "nominal", "high", "unknown"]
SourceClass = Literal[
    "presumed_vegetation",
    "active_volcano",
    "other_static",
    "offshore_water",
    "unknown_nrt",
]
LifecycleStatus = Literal["candidate", "active", "cooling", "closed", "merged"]
EvidenceTier = Literal[
    "externally_confirmed_wildfire",
    "probable_wildfire",
    "suspected_wildfire",
    "thermal_detection",
    "volcanic_or_persistent_source",
    "other_thermal_anomaly",
    "unclassified",
]
ThermalPersistenceTier = Literal[
    "single_detection",
    "single_overpass_cluster",
    "multi_overpass_persistent",
    "multi_sensor_corroborated",
    "low_confidence_cluster",
]
ExternalConfirmationStatus = Literal[
    "unverified",
    "externally_confirmed",
    "externally_refuted",
    "burned_area_supported",
    "conflicting",
]
Stance = Literal["supports", "refutes", "inconclusive", "unverified"]
Hypothesis = Literal["vegetation_fire", "burned_surface", "non_wildfire_origin"]
VerificationClass = Literal[
    "verified_primary_source",
    "verified_secondary_source",
    "unverified_reference",
    "invalid_reference",
    "satellite_observation",  # not a document: reproducible measurement, see observation_status
]
SATELLITE_EVIDENCE_TYPES = {"sentinel2_dnbr", "modis_mcd64a1"}
PhenomenonLabel = Literal[
    "wildfire",
    "volcanic",
    "landfill_urban",
    "agricultural_or_controlled_burn",
    "false_positive",
    "unverifiable_cloud_occluded",
    "inconclusive",
]
RunMode = Literal["incremental", "historical_backfill", "multisensor_pilot"]
RunStatus = Literal["running", "completed", "failed"]

GEOMETRY_SEMANTICS_ENVELOPE = "thermal_detection_envelope_not_burned_area"
GEOMETRY_REPRESENTATION_UNION = "multipolygon_sensor_footprint_union"


class ExternalEvidenceRecord(BaseModel):
    source_agency: str
    record_id: str
    evidence_type: str
    verified_at_utc: datetime
    # Legacy (v1.3) reading with respect to "is this a wildfire?". Kept for storage compatibility; decisions use `stance`.
    status: Literal["confirmed", "refuted", "inconclusive"] = "inconclusive"
    phenomenon_label: PhenomenonLabel = "inconclusive"
    s2_scar_observed: Optional[bool] = None
    s2_pre_item_id: Optional[str] = None
    s2_post_item_id: Optional[str] = None
    s2_dnbr_p90: Optional[float] = None
    s2_burned_area_ha: Optional[float] = None
    reported_burned_ha: Optional[float] = None
    source_url: Optional[str] = None
    notes: str = ""

    # --- v1.3.1 evidence governance
    stance: Stance = "unverified"
    hypothesis: Hypothesis = "vegetation_fire"
    evidence_domain: Literal["documentary", "satellite"] = "documentary"
    verification_class: VerificationClass = "unverified_reference"
    observation_status: Optional[str] = None
    document_title: Optional[str] = None
    document_id: Optional[str] = None
    published_date: Optional[str] = None
    event_date_reported: Optional[str] = None
    claim: Optional[str] = None
    verification_method: Optional[str] = None
    consulted_at_utc: Optional[datetime] = None
    archive_path: Optional[str] = None
    archive_sha256: Optional[str] = None
    temporal_match: Optional[bool] = None
    spatial_match: Optional[bool] = None
    spatial_distance_km: Optional[float] = None
    derived_from_satellite_only: bool = False
    independence_group: Optional[str] = None
    superseded_by_record_id: Optional[str] = None
    superseded_reason: Optional[str] = None

    @model_validator(mode="before")
    @classmethod
    def _bridge_legacy_status(cls, data):
        """v1.3 records only had `status`; v1.3.1 records declare `stance`. Derive the missing one."""
        if not isinstance(data, dict):
            return data
        d = dict(data)
        d.setdefault("evidence_domain", "satellite" if d.get("evidence_type") in SATELLITE_EVIDENCE_TYPES else "documentary")
        if d["evidence_domain"] == "satellite":
            d.setdefault("hypothesis", "burned_surface")
            d.setdefault("verification_class", "satellite_observation")
        if "stance" not in d:
            d["stance"] = {"confirmed": "supports", "refuted": "refutes"}.get(d.get("status"), "inconclusive")
        if "status" not in d:
            fire, st = d.get("hypothesis", "vegetation_fire"), d["stance"]
            d["status"] = ("inconclusive" if fire == "burned_surface" or st not in {"supports", "refutes"}
                           else "confirmed" if (fire == "vegetation_fire") == (st == "supports") else "refuted")
        return d

    @model_validator(mode="after")
    def _superseded_needs_reason(self):
        if self.superseded_by_record_id and not (self.superseded_reason or "").strip():
            raise ValueError("superseded_reason is required when a record is superseded.")
        return self

    @field_validator("consulted_at_utc")
    @classmethod
    def _validate_consulted_utc(cls, v: Optional[datetime]) -> Optional[datetime]:
        return ensure_utc(v, allow_naive_utc=False) if v is not None else None

    @field_validator("source_agency", "record_id")
    @classmethod
    def _validate_non_empty(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("source_agency and record_id must be non-empty.")
        return v.strip()

    @field_validator("verified_at_utc")
    @classmethod
    def _validate_utc(cls, v: datetime) -> datetime:
        return ensure_utc(v, allow_naive_utc=False)


class DetectionRecord(BaseModel):
    detection_uid: str
    run_id: str
    source_product: str
    sensor_family: str
    satellite: str
    instrument: str
    processing_tier: ProcessingTier
    version: str
    latitude: float = Field(ge=-90.0, le=90.0)
    longitude: float = Field(ge=-180.0, le=180.0)
    acq_date: str
    acq_time_hhmm: str
    acq_datetime_utc: datetime
    acq_datetime_local: str
    brightness_primary_k: Optional[float] = None
    brightness_secondary_k: Optional[float] = None
    frp_mw: Optional[float] = Field(default=None, ge=0.0, allow_inf_nan=False)  # None: not reported or impossible, never 0
    scan_km: Optional[float] = None
    track_km: Optional[float] = None
    footprint_radius_km: float = Field(gt=0.0, allow_inf_nan=False)
    daynight: str
    confidence_raw: str
    confidence_tier: ConfidenceTier
    firms_type: Optional[int] = None
    source_class: SourceClass
    superseded_by: Optional[str] = None
    raw_file_or_url: str
    raw_metadata_json: str = "{}"
    ingested_at_utc: datetime

    @field_validator("acq_datetime_utc", "ingested_at_utc")
    @classmethod
    def _validate_utc(cls, v: datetime) -> datetime:
        return ensure_utc(v, allow_naive_utc=False)


class FireEventRecord(BaseModel):
    event_id: str
    event_uuid: str
    lifecycle_status: LifecycleStatus
    evidence_tier: EvidenceTier
    thermal_persistence_tier: ThermalPersistenceTier = "single_detection"
    external_confirmation_status: ExternalConfirmationStatus = "unverified"
    external_evidence_json: str = "[]"
    canonical_event_id: Optional[str] = None
    first_seen_utc: datetime
    last_seen_utc: datetime
    duration_hours: float = Field(ge=0.0)
    detection_count: int = Field(ge=0)
    active_detection_count: int = Field(ge=0)
    pre_merge_detection_count: Optional[int] = None
    pre_merge_frp_total_mw: Optional[float] = None
    overpass_count: int = Field(ge=0)
    sensor_count: int = Field(ge=0)
    sensors_json: str
    nominal_high_count: int = Field(ge=0)
    low_conf_count: int = Field(ge=0)
    frp_total_mw: float = Field(ge=0.0)
    frp_max_mw: float = Field(ge=0.0)
    frp_mean_mw: float = Field(ge=0.0)
    frp_max_overpass_sum_mw: float = Field(default=0.0, ge=0.0)
    centroid_lat: float
    centroid_lon: float
    thermal_envelope_wkt: str
    thermal_envelope_km2: float = Field(ge=0.0)
    area_projection_epsg: int = 32719
    geometry_semantics: str = GEOMETRY_SEMANTICS_ENVELOPE
    geometry_representation: str = GEOMETRY_REPRESENTATION_UNION
    nearest_locality_name: Optional[str] = None
    nearest_locality_km: Optional[float] = None
    uncertainty_flags_json: str
    corroboration_flags_json: str = "[]"
    classification_rationale_json: str = "{}"
    engine_version: str
    updated_at_utc: datetime

    @field_validator("first_seen_utc", "last_seen_utc", "updated_at_utc")
    @classmethod
    def _validate_utc(cls, v: datetime) -> datetime:
        return ensure_utc(v, allow_naive_utc=False)


class EventDetectionLinkRecord(BaseModel):
    detection_uid: str
    initial_event_id: str
    current_event_id: str
    associated_at_utc: datetime
    association_distance_km: float = Field(ge=0.0)
    time_since_prev_hours: float = Field(ge=0.0)
    association_reason: str

    @field_validator("associated_at_utc")
    @classmethod
    def _validate_utc(cls, v: datetime) -> datetime:
        return ensure_utc(v, allow_naive_utc=False)


class EventMergeRecord(BaseModel):
    merge_id: str
    merged_event_id: str
    canonical_event_id: str
    merged_at_utc: datetime
    trigger_detection_uid: str
    merge_distance_km: float = Field(ge=0.0)
    reason: str

    @field_validator("merged_at_utc")
    @classmethod
    def _validate_utc(cls, v: datetime) -> datetime:
        return ensure_utc(v, allow_naive_utc=False)


class IngestionRunRecord(BaseModel):
    run_id: str
    started_at_utc: datetime
    finished_at_utc: Optional[datetime] = None
    status: RunStatus
    mode: RunMode
    sources_json: str
    bbox: str
    records_fetched: int = 0
    records_inserted: int = 0
    records_updated: int = 0
    records_deduplicated: int = 0
    records_superseded: int = 0
    engine_version: str
    config_hash: str
    error_message: Optional[str] = None

    @field_validator("started_at_utc")
    @classmethod
    def _validate_started_utc(cls, v: datetime) -> datetime:
        return ensure_utc(v, allow_naive_utc=False)

    @field_validator("finished_at_utc")
    @classmethod
    def _validate_finished_utc(cls, v: Optional[datetime]) -> Optional[datetime]:
        return ensure_utc(v, allow_naive_utc=False) if v is not None else None
