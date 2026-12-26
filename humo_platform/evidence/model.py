"""One statement of one document about one event. The item records what is known and names what is not."""
from __future__ import annotations

import calendar
import hashlib
import json
import re
from datetime import date, datetime
from typing import Any, Literal, Optional
from urllib.parse import urlsplit

from pydantic import Field, field_validator, model_validator

from humo_platform.epistemic.types import _check_json, _Frozen
from humo_platform.time_utils import ensure_utc

Side = Literal["supporting", "contradicting"]


class DateWindow(_Frozen):
    """A date known to within [earliest, latest]. '2025-01' is a month, not the first of January."""
    earliest: date
    latest: date

    @model_validator(mode="after")
    def _ordered(self):
        if self.latest < self.earliest:
            raise ValueError("date window: latest < earliest")
        return self

    @property
    def days(self) -> int:
        return (self.latest - self.earliest).days

    @classmethod
    def parse(cls, text: Optional[str]) -> Optional["DateWindow"]:
        """'YYYY', 'YYYY-MM', 'YYYY-MM-DD' or 'A/B'. None when the text is not a date: never guess."""
        if not text:
            return None
        if "/" in text:
            a, b = (cls.parse(p.strip()) for p in text.split("/", 1))
            return cls(earliest=a.earliest, latest=b.latest) if a and b and a.earliest <= b.latest else None
        m = re.fullmatch(r"(\d{4})(?:-(\d{2}))?(?:-(\d{2}))?(?:T.*)?", text.strip())
        if not m:
            return None
        y, mo, d = (int(g) if g else None for g in m.groups())
        try:
            if d:
                return cls(earliest=date(y, mo, d), latest=date(y, mo, d))
            if mo:
                return cls(earliest=date(y, mo, 1), latest=date(y, mo, calendar.monthrange(y, mo)[1]))
            return cls(earliest=date(y, 1, 1), latest=date(y, 12, 31))
        except ValueError:
            return None


class Location(_Frozen):
    """Where the document places the fire. `alternatives` are the other places the same name could mean."""
    kind: Literal["printed_coordinates", "gazetteer", "area", "undetermined"] = "undetermined"
    lat: Optional[float] = Field(default=None, ge=-90, le=90)
    lon: Optional[float] = Field(default=None, ge=-180, le=180)
    uncertainty_km: Optional[float] = Field(default=None, gt=0)   # stated or measured; None = the policy default for `kind`
    distance_km: Optional[float] = Field(default=None, ge=0)      # to the nearest detection of the event, when already computed
    name: Optional[str] = None
    admin_area: Optional[str] = None
    alternatives: tuple[tuple[float, float], ...] = ()


class Revision(_Frozen):
    """Why an item was replaced, by whom and when. All four are required: an anonymous replacement is not a correction."""
    replaced_by: str = Field(min_length=1)
    reason: str = Field(min_length=1)
    reviewed_by: Optional[str] = None
    revised_at: Optional[datetime] = None


class EvidenceItem(_Frozen):
    item_id: str = Field(min_length=1)
    subject_event_id: str = Field(min_length=1)
    # what it says
    hypothesis: Literal["vegetation_fire", "burned_surface", "non_wildfire_origin"]
    stance: Literal["supports", "refutes", "inconclusive", "unverified"]
    statement: str = ""                                            # summary in our own words
    excerpt: Optional[str] = Field(default=None, max_length=200)   # short quotation; the document itself stays in the archive
    reported_area_ha: Optional[float] = Field(default=None, ge=0)
    # who says it and on what basis
    declared_level: Literal["primary", "secondary", "derived", "undetermined"] = "undetermined"
    issuing_body: str = ""                                         # who wrote or published the document
    attributed_to: tuple[str, ...] = ()                            # bodies whose statement it relays
    derived_from: tuple[str, ...] = ()                             # item ids, or any reference to an upstream document
    basis: Literal["field", "institutional", "mixed", "satellite_only", "undetermined"] = "undetermined"
    # how to find it again
    verification: Literal["verified", "unverified", "invalid"] = "unverified"
    source_url: Optional[str] = None
    document_id: Optional[str] = None
    locator: Optional[str] = None                                  # page, row or section inside the document
    content_sha256: Optional[str] = None
    archive_ref: Optional[str] = None
    accessed_at: Optional[datetime] = None
    licence: Optional[str] = None
    redistribution: Literal["allowed", "restricted", "unclear"] = "unclear"
    # when and where
    document_date: Optional[DateWindow] = None
    event_start: Optional[DateWindow] = None
    event_end: Optional[DateWindow] = None
    location: Location = Location()
    # who loaded it
    extracted_by: Optional[str] = None
    reviewed_by: Optional[str] = None
    revision: Optional[Revision] = None
    undetermined: tuple[str, ...] = ()                             # fields the origin could not answer
    legacy: Optional[dict[str, Any]] = None                        # original record, untouched

    @field_validator("accessed_at")
    @classmethod
    def _utc(cls, v):
        return None if v is None else ensure_utc(v, allow_naive_utc=False)

    @field_validator("legacy")
    @classmethod
    def _json(cls, v):
        _check_json(v)
        return v

    @property
    def side(self) -> Optional[Side]:
        """Side taken on 'vegetation fire'. Denying another origin, or speaking of burned surface, says nothing about it."""
        if self.hypothesis == "vegetation_fire":
            return {"supports": "supporting", "refutes": "contradicting"}.get(self.stance)
        return "contradicting" if (self.hypothesis, self.stance) == ("non_wildfire_origin", "supports") else None

    @property
    def digest(self) -> str:
        return hashlib.sha256(json.dumps(self.model_dump(mode="json"), sort_keys=True).encode("utf-8")).hexdigest()


def canonical_url(url: Optional[str]) -> Optional[str]:
    """Same page, same key: ignores scheme, www, AMP variants, tracking parameters, fragment and trailing slash."""
    if not url:
        return None
    u = urlsplit(url.strip() if "://" in url else f"https://{url.strip()}")
    parts = [p for p in u.path.split("/") if p and p != "amp"]
    query = "&".join(sorted(q for q in u.query.split("&") if q and not re.match(r"(utm_|fbclid|gclid|amp)", q)))
    return f"{(u.hostname or '').removeprefix('www.')}/{'/'.join(parts)}{'?' + query if query else ''}"


def is_specific_url(url: Optional[str]) -> bool:
    """False for home and section pages. A specific page has an identifier, a long slug or a document extension."""
    key = canonical_url(url)
    if not key:
        return False
    path = key.split("/", 1)[1]
    return bool(re.search(r"\d{3,}|(?:[^/-]+-){3,}|\.(pdf|xlsx?|csv|docx?)$", path, re.I))


def valid_sha256(h: Optional[str]) -> bool:
    return bool(h and re.fullmatch(r"[0-9a-f]{64}", h))
