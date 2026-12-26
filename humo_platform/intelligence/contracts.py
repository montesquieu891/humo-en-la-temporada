"""Shared contract between the intelligence engines and whatever consumes them.

Each engine answers ONE question about ONE subject and returns a `Finding`. Engines never read each other's findings;
only the resolver combines them. A finding that could not be computed says why; it never turns into a negative.
"""
from __future__ import annotations

from typing import Annotated, Any, Literal, Optional, Protocol, Sequence

from pydantic import Field, field_validator, model_validator

from humo_platform.epistemic.types import Coverage, InputRef, ResultStatus, Subject, Uncertainty, _check_json, _Frozen

CONTRACT_VERSION = "1.1"

Question = Literal["event_grouping", "site_context", "thermal_signal", "burned_surface", "documentary_evidence"]
# What the finding says about the hypothesis "vegetation fire", kept apart from its value.
Stance = Literal["supports", "contradicts", "contested", "neutral"]
Maturity = Literal["verified", "partially_verified", "experimental", "not_verified"]
Code = Annotated[str, Field(pattern=r"^[a-z0-9_]+$")]

# Classes each question may emit. Simulation and forecast can never reach the resolver.
LEVELS_BY_QUESTION: dict[str, frozenset[str]] = {
    "event_grouping": frozenset({"inference"}),
    "site_context": frozenset({"inference"}),
    "thermal_signal": frozenset({"inference"}),
    "burned_surface": frozenset({"inference", "estimate"}),
    "documentary_evidence": frozenset({"external_confirmation"}),
}
# Stances each question may take. Only a document can speak against fire: a weak signal, an unburned-looking image or a
# known heat source nearby are not evidence that nothing burned.
STANCES_BY_QUESTION: dict[str, frozenset[str]] = {
    "event_grouping": frozenset({"neutral"}),
    "site_context": frozenset({"neutral"}),
    "thermal_signal": frozenset({"supports", "neutral"}),
    "burned_surface": frozenset({"supports", "neutral"}),
    "documentary_evidence": frozenset({"supports", "contradicts", "contested", "neutral"}),
}


MIN_ABSENCE_COVERAGE = 0.60  # share of the area that must be seen before saying "not there"; same limit as burn.imagery.MIN_CLEAR
AREA_OR_LENGTH_UNITS = frozenset({"ha", "km", "km2", "m2", "m"})


class _FrozenDict(dict):
    """A dict that still compares and serialises as one, but cannot change after validation."""
    def _refuse(self, *_: Any, **__: Any):
        raise TypeError("a validated finding cannot be changed")
    __setitem__ = __delitem__ = __ior__ = clear = pop = popitem = setdefault = update = _refuse


class _FrozenList(list):
    def _refuse(self, *_: Any, **__: Any):
        raise TypeError("a validated finding cannot be changed")
    __setitem__ = __delitem__ = __iadd__ = __imul__ = append = clear = extend = insert = pop = remove = reverse = sort = _refuse


def _freeze(v: Any) -> Any:
    if isinstance(v, dict):
        return _FrozenDict({k: _freeze(x) for k, x in v.items()})
    return _FrozenList(_freeze(x) for x in v) if isinstance(v, list) else v


class Finding(_Frozen):
    """One answer to one question.

    `inputs`: `ref` names the thing and `content_sha256` its version, so the same `ref` with another hash means the
    finding looked at another version. For the detections of an event use kind='detection_set' and ref=<event_id>, with
    `epistemic.identity.detection_set_sha256`. Declare what a source was built from (e.g. the satellite product behind a
    document): the resolver counts findings that share an input as one line of evidence, not two.
    `recurrent_or_static`: only for site_context, where it is mandatory when there is a value.
    """

    contract_version: Literal["1.0", "1.1"] = CONTRACT_VERSION
    question: Question
    subject: Subject
    engine_id: str = Field(min_length=1)
    engine_version: str = Field(min_length=1)
    epistemic_level: Literal["inference", "estimate", "external_confirmation"]
    result_status: ResultStatus
    stance: Stance = "neutral"
    value: Any = None
    unit: Optional[str] = None
    uncertainty: Uncertainty
    coverage: Optional[Coverage] = None
    basis: tuple[Code, ...] = ()
    limitations: tuple[Code, ...] = ()
    inputs: tuple[InputRef, ...] = Field(min_length=1)
    maturity: Maturity = "experimental"
    recurrent_or_static: Optional[bool] = None

    @field_validator("value")
    @classmethod
    def _json(cls, v):
        _check_json(v)
        return _freeze(v)

    @model_validator(mode="after")
    def _rules(self):
        if self.epistemic_level not in LEVELS_BY_QUESTION[self.question]:
            raise ValueError(f"{self.question} cannot emit {self.epistemic_level}")
        if (self.result_status == "value") != (self.value is not None):
            raise ValueError("only result_status='value' carries a value")
        if self.result_status != "value" and self.stance != "neutral":
            raise ValueError("a missing, failed or absent result takes no stance")
        if self.result_status == "verified_absence" and not (
                self.coverage and (self.coverage.fraction or 0) >= MIN_ABSENCE_COVERAGE):
            raise ValueError(f"verified_absence requires coverage of at least {MIN_ABSENCE_COVERAGE:.0%}")
        if self.question == "burned_surface" and not isinstance(self.value, bool) and isinstance(self.value, (int, float)) and self.value <= 0:
            raise ValueError("no burned surface is a verified_absence with its coverage, never a value of zero")
        if self.question == "thermal_signal" and self.unit in AREA_OR_LENGTH_UNITS:
            raise ValueError("a thermal signal does not measure an area or a length")
        if self.stance not in STANCES_BY_QUESTION[self.question]:
            raise ValueError(f"{self.question} cannot take the stance {self.stance}")
        if (self.recurrent_or_static is not None) != (self.question == "site_context" and self.result_status == "value"):
            raise ValueError("site_context with a value states recurrent_or_static; nothing else does")
        if self.question == "documentary_evidence" and self.stance != "neutral" and not any(
                i.kind == "external_record" for i in self.inputs):
            raise ValueError("a documentary stance cites at least one external_record")
        if any(i.epistemic_level in {"simulation", "forecast"} for i in self.inputs):
            raise ValueError("a finding cannot derive from a simulation or a forecast")
        return self


class Engine(Protocol):
    engine_id: str
    engine_version: str

    def assess(self, subject: Subject, **data: Any) -> Finding: ...


class Resolver(Protocol):
    def __call__(self, findings: Sequence[Finding], subject: Optional[Subject] = None) -> Any: ...
