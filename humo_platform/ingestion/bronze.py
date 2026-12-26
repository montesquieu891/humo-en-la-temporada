"""Bronze: the exact bytes received, addressed by content, plus one receipt per download.

  objects/ab/<sha256>.csv   exact bytes, written once
  fetches/<fetch_id>.json   what was asked (never the key), when, HTTP status, rows, and which object answered

The same bytes can answer many requests (every empty answer is the same header), so receipts and objects are separate.
Everything is written to a temporary file and renamed: a killed process leaves no half object.
"""
from __future__ import annotations

import hashlib
import json
import os
import uuid
from datetime import datetime
from pathlib import Path
from typing import Iterable, Iterator, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from humo_platform.time_utils import ensure_utc

RAW_REF_PREFIX = "bronze:sha256:"


class BronzeError(RuntimeError):
    pass


def sha256_bytes(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def write_atomic(path: Path, raw: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{uuid.uuid4().hex[:8]}.tmp")
    try:
        with tmp.open("wb") as f:
            f.write(raw)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


class RawFetch(BaseModel):
    """Receipt of one raw input. `fetched_at_utc` is when HUMO got it: the earliest time it could have been used.
    It is None for files of unknown download date; that date is never guessed."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    fetch_id: str = Field(pattern=r"^[0-9a-f]{32}$")
    kind: Literal["firms_area_api", "local_file"]
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    bytes: int = Field(ge=0)
    rows: int = Field(ge=0)
    source_product: Optional[str] = None
    request: dict[str, str | int] = {}
    http_status: Optional[int] = None
    fetched_at_utc: Optional[datetime] = None

    @field_validator("fetched_at_utc")
    @classmethod
    def _utc(cls, v):
        return None if v is None else ensure_utc(v)

    @property
    def raw_ref(self) -> str:
        return RAW_REF_PREFIX + self.sha256

    @classmethod
    def build(cls, kind: str, raw: bytes, rows: int, source_product: Optional[str] = None, request: Optional[dict] = None,
              http_status: Optional[int] = None, fetched_at_utc: Optional[datetime] = None) -> "RawFetch":
        sha = sha256_bytes(raw)
        at = ensure_utc(fetched_at_utc).isoformat() if fetched_at_utc else None
        key = json.dumps([kind, sha, source_product, request or {}, at], sort_keys=True)
        return cls(fetch_id=sha256_bytes(key.encode("utf-8"))[:32], kind=kind, sha256=sha, bytes=len(raw), rows=rows, source_product=source_product,
                   request=request or {}, http_status=http_status, fetched_at_utc=fetched_at_utc)


class BronzeStore:
    def __init__(self, root: Path, secrets: Iterable[str] = ()) -> None:
        self.root = Path(root)
        self._secrets = [s for s in secrets if s]

    def object_path(self, sha: str) -> Path:
        return self.root / "objects" / sha[:2] / f"{sha}.csv"

    def put(self, raw: bytes, fetch: RawFetch) -> RawFetch:
        """Store the object first and the receipt last: a receipt always has its object."""
        receipt = fetch.model_dump_json(indent=1).encode("utf-8")
        if any(s.encode("utf-8") in raw or s.encode("utf-8") in receipt for s in self._secrets):
            raise BronzeError("The body or the request contains the API key: not archived.")
        if sha256_bytes(raw) != fetch.sha256:
            raise BronzeError("The receipt does not describe these bytes.")
        obj = self.object_path(fetch.sha256)
        if not obj.exists() or sha256_bytes(obj.read_bytes()) != fetch.sha256:
            write_atomic(obj, raw)
        rec = self.root / "fetches" / f"{fetch.fetch_id}.json"
        if not rec.exists():
            write_atomic(rec, receipt)
        return fetch

    def get(self, sha: str) -> bytes:
        p = self.object_path(sha)
        if not p.exists():
            raise BronzeError(f"Missing raw object {sha}")
        raw = p.read_bytes()
        if sha256_bytes(raw) != sha:
            raise BronzeError(f"Raw object {sha} was altered")
        return raw

    def fetches(self) -> Iterator[RawFetch]:
        """Oldest first; undated files before dated downloads."""
        out = [RawFetch.model_validate_json(p.read_text(encoding="utf-8")) for p in sorted((self.root / "fetches").glob("*.json"))]
        yield from sorted(out, key=lambda f: (f.fetched_at_utc is not None, f.fetched_at_utc.isoformat() if f.fetched_at_utc else "", f.source_product or "", f.fetch_id))

    def problems(self) -> list[str]:
        """Receipts whose object is missing or altered."""
        out = []
        for f in self.fetches():
            try:
                self.get(f.sha256)
            except BronzeError as e:
                out.append(f"{f.fetch_id}: {e}")
        return out
