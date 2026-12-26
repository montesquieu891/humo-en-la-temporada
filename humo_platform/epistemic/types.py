"""Assertion types for the seven epistemic classes. Extracted verbatim from EPISTEMIC_CORE_SPEC section 4.1."""
from __future__ import annotations

import math
from datetime import datetime
from typing import Annotated, Any, Literal, Optional, Union

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, field_validator, model_validator

from humo_platform.time_utils import ensure_utc

EpistemicLevel = Literal["observation", "detection", "inference", "estimate",
                         "simulation", "forecast", "external_confirmation"]
ResultStatus = Literal["value", "verified_absence", "insufficient_data", "failed", "not_evaluated"]
MODEL_LEVELS = frozenset({"simulation", "forecast"})


def _check_json(o: Any) -> None:
    """Solo tipos JSON y números finitos. allow_inf_nan no alcanza a los campos Any."""
    if isinstance(o, dict):
        if not all(isinstance(k, str) for k in o):
            raise ValueError("las claves deben ser texto")
        for v in o.values():
            _check_json(v)
    elif isinstance(o, (list, tuple)):
        for v in o:
            _check_json(v)
    elif isinstance(o, float):
        if not math.isfinite(o):
            raise ValueError("numero no finito")
    elif not (o is None or isinstance(o, (str, int, bool))):
        raise ValueError(f"tipo no JSON: {type(o).__name__}")


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", allow_inf_nan=False)


class Interval(_Frozen):
    kind: Literal["interval"] = "interval"
    lower: float
    upper: float
    level: Optional[float] = Field(gt=0, lt=1)      # None si el rango no es estadístico
    basis: str = Field(min_length=1)

    @model_validator(mode="after")
    def _ordered(self):
        if self.lower > self.upper:
            raise ValueError("interval: lower > upper")
        return self


class Ensemble(_Frozen):
    kind: Literal["ensemble"] = "ensemble"
    n_members: int = Field(ge=2)
    quantiles: dict[str, float] = Field(min_length=1)


class CalibratedProbability(_Frozen):
    kind: Literal["calibrated_probability"] = "calibrated_probability"
    p: float = Field(ge=0, le=1)
    calibration_ref: str = Field(min_length=1)


class Categorical(_Frozen):
    kind: Literal["categorical"] = "categorical"
    category: str = Field(min_length=1)
    scale: str = Field(min_length=1)


class NotQuantified(_Frozen):
    kind: Literal["not_quantified"] = "not_quantified"
    reason: str = Field(pattern=r"^[a-z0-9_]+$")


Uncertainty = Annotated[Union[Interval, Ensemble, CalibratedProbability, Categorical, NotQuantified],
                        Field(discriminator="kind")]


class Subject(_Frozen):
    type: Literal["event", "place", "area", "layer", "detection_set"]
    id: str = Field(min_length=1)


class Coverage(_Frozen):
    footprint_ref: str = Field(min_length=1)
    fraction: Optional[float] = Field(default=None, ge=0, le=1)


class Resolution(_Frozen):
    spatial_m: Optional[float] = Field(default=None, gt=0)
    temporal_s: Optional[float] = Field(default=None, gt=0)


class InputRef(_Frozen):
    kind: Literal["assertion", "detection_set", "stac_item", "layer_version", "external_record", "raw_file"]
    ref: str = Field(min_length=1)
    epistemic_level: EpistemicLevel
    content_sha256: Optional[str] = Field(default=None, pattern=r"^[0-9a-f]{64}$")


class _Assertion(_Frozen):
    subject: Subject
    predicate: str = Field(pattern=r"^[a-z][a-z0-9_]+$")
    result_status: ResultStatus
    value: Any = None
    unit: Optional[str] = None
    phenomenon_start: datetime
    phenomenon_end: datetime
    available_at: Optional[datetime] = None
    issued_at: Optional[datetime] = None
    processed_at: datetime
    scenario: Optional[dict[str, Any]] = None
    source_ids: tuple[str, ...] = Field(min_length=1)
    method_id: str = Field(min_length=1)
    method_version: str = Field(min_length=1)
    config_hash: str = Field(min_length=8)
    coverage: Coverage
    resolution: Resolution
    uncertainty: Uncertainty
    limitations: tuple[Annotated[str, Field(pattern=r"^[a-z0-9_]+$")], ...] = ()
    inputs: tuple[InputRef, ...] = ()
    run_id: Optional[str] = None

    @field_validator("phenomenon_start", "phenomenon_end", "available_at", "issued_at", "processed_at")
    @classmethod
    def _utc(cls, v):
        return None if v is None else ensure_utc(v, allow_naive_utc=False)

    @field_validator("value", "scenario")
    @classmethod
    def _json(cls, v):
        _check_json(v)
        return v

    @model_validator(mode="after")
    def _rules(self):
        if self.phenomenon_end < self.phenomenon_start:
            raise ValueError("phenomenon_end < phenomenon_start")
        if (self.result_status == "value") != (self.value is not None):
            raise ValueError("E-05: solo result_status='value' lleva valor")
        if self.result_status == "verified_absence" and not self.coverage.fraction:
            raise ValueError("E-05: afirmar ausencia exige cobertura")
        if self.result_status == "failed" and self.run_id is None:
            raise ValueError("E-05: una falla se registra con su corrida")
        if self.origin == "computed" and not self.inputs:
            raise ValueError("E-06: un resultado calculado declara sus entradas")
        if self.epistemic_level not in MODEL_LEVELS and any(
                i.epistemic_level in MODEL_LEVELS for i in self.inputs):
            raise ValueError(f"E-02: {self.epistemic_level} no puede derivar de una simulacion o pronostico")
        return self


class Observation(_Assertion):
    epistemic_level: Literal["observation"] = "observation"
    origin: Literal["ingested"] = "ingested"                     # E-04


class Detection(_Assertion):
    epistemic_level: Literal["detection"] = "detection"
    origin: Literal["ingested"] = "ingested"                     # E-04


class Inference(_Assertion):
    epistemic_level: Literal["inference"] = "inference"
    origin: Literal["ingested", "computed"] = "computed"


class Estimate(_Assertion):
    epistemic_level: Literal["estimate"] = "estimate"
    origin: Literal["ingested", "computed"] = "computed"


class Simulation(_Assertion):
    epistemic_level: Literal["simulation"] = "simulation"
    origin: Literal["ingested", "computed"] = "computed"
    scenario: dict[str, Any] = Field(min_length=1)               # supuestos obligatorios


class Forecast(_Assertion):
    epistemic_level: Literal["forecast"] = "forecast"
    origin: Literal["ingested", "computed"] = "computed"
    issued_at: datetime

    @model_validator(mode="after")
    def _future(self):
        if self.phenomenon_end <= self.issued_at:
            raise ValueError("un pronostico afirma algo posterior a su emision")
        return self


class ExternalConfirmation(_Assertion):
    epistemic_level: Literal["external_confirmation"] = "external_confirmation"
    origin: Literal["external_statement"] = "external_statement"  # E-03


AnyAssertion = Annotated[
    Union[Observation, Detection, Inference, Estimate, Simulation, Forecast, ExternalConfirmation],
    Field(discriminator="epistemic_level")]
ASSERTION_ADAPTER = TypeAdapter(AnyAssertion)


def revalidate(a: _Assertion) -> _Assertion:
    """model_copy y model_construct saltean la validación: todo límite de escritura pasa por acá."""
    return ASSERTION_ADAPTER.validate_python(a.model_dump())
