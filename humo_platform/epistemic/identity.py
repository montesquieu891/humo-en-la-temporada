"""Deterministic identity and content hashes (EPISTEMIC_CORE_SPEC section 5).

The identifier summarises the question and its inputs, not the answer. Same identifier with another answer is an error
(E-11), so a calculation that does not reproduce is caught instead of being stored twice.
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime
from typing import Any, Iterable, Mapping, MutableMapping

from humo_platform.epistemic.types import revalidate
from humo_platform.time_utils import ensure_utc

FLOAT_DECIMALS = 6
IDENTITY_FIELDS = ("subject", "predicate", "phenomenon_start", "phenomenon_end", "issued_at", "scenario",
                   "source_ids", "method_id", "method_version", "config_hash", "inputs")
CONTENT_FIELDS = IDENTITY_FIELDS + ("epistemic_level", "origin", "result_status", "value", "unit", "uncertainty",
                                    "limitations", "coverage", "resolution", "available_at")
DETECTION_STATE_FIELDS = ("detection_uid", "acq_datetime_utc", "latitude", "longitude", "footprint_radius_km",
                          "frp_mw", "confidence_raw", "confidence_tier", "firms_type", "source_class", "version",
                          "brightness_primary_k", "brightness_secondary_k")


class NonReproducibleResult(ValueError):
    """E-11: same question, method, configuration and inputs, different answer."""


def _norm(o: Any) -> Any:
    if isinstance(o, datetime):
        return ensure_utc(o, allow_naive_utc=False).strftime("%Y-%m-%dT%H:%M:%S.%fZ")
    if isinstance(o, bool) or o is None or isinstance(o, (str, int)):
        return o
    if isinstance(o, float):
        r = round(o, FLOAT_DECIMALS)
        return int(r) if r == r and r not in (float("inf"), float("-inf")) and r.is_integer() else r
    if isinstance(o, Mapping):
        return {str(k): _norm(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_norm(v) for v in o]
    raise TypeError(f"not canonical: {type(o).__name__}")


def canonical_json(o: Any) -> str:
    return json.dumps(_norm(o), sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)


def sha256_hex(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _view(a, fields: Iterable[str]) -> dict:
    d = a.model_dump()
    v = {k: d[k] for k in fields}
    v["source_ids"] = sorted(v["source_ids"])
    v["inputs"] = sorted(v["inputs"], key=canonical_json)
    if "limitations" in v:
        v["limitations"] = sorted(v["limitations"])
    if d["result_status"] == "failed":  # each failure belongs to its run and never takes the place of the result
        v["failed_run_id"] = d["run_id"]
    return v


def assertion_id(a) -> str:
    return "ASR-" + sha256_hex(canonical_json(_view(a, IDENTITY_FIELDS)))[:24]


def content_sha256(a) -> str:
    return sha256_hex(canonical_json(_view(a, CONTENT_FIELDS)))


def detection_set_sha256(rows: Iterable[Mapping[str, Any]]) -> str:
    """Hash of the detections WITH their attributes: the provider can correct FRP or type without changing the uid."""
    lines = sorted(canonical_json({k: r[k] for k in DETECTION_STATE_FIELDS}) for r in rows)
    return sha256_hex("\n".join(lines))


def record_draft(index: MutableMapping[str, str], a) -> str:
    """Validate, identify and index a draft as {assertion_id: content_sha256}. Idempotent; raises on E-11."""
    a = revalidate(a)
    aid, sha = assertion_id(a), content_sha256(a)
    if index.setdefault(aid, sha) != sha:
        raise NonReproducibleResult(f"E-11: {aid} already stored with other content")
    return aid
