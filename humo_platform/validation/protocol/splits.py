"""Registry of evaluation sets and the guard that stops a used set from supporting a confirmatory claim.

State only moves forward: unopened -> inspected -> spent. The log is a hash chain, so later edits show; the file can still be
replaced as a whole, so it must live in git and the reserved set needs a custodian outside the project.
"""
from __future__ import annotations

import hashlib
import json
import os
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Mapping

ROLES, STATES = ("DEV", "VALIDATION", "TEST", "RESERVED"), ("unopened", "inspected", "spent")


class SplitError(RuntimeError):
    pass


@dataclass(frozen=True)
class Split:
    name: str
    role: str
    start: str  # inclusive, ISO date
    end: str  # inclusive, ISO date
    region: str
    status: str = "unopened"
    note: str = ""

    def __post_init__(self) -> None:
        if self.role not in ROLES or self.status not in STATES or not self.name or not self.region:
            raise SplitError(f"invalid split {self}")
        if date.fromisoformat(self.start) > date.fromisoformat(self.end):
            raise SplitError(f"{self.name}: start after end")

    def overlaps(self, o: "Split") -> bool:
        return self.region == o.region and self.start <= o.end and o.start <= self.end


def _h(prev: str, entry: dict[str, Any]) -> str:
    return hashlib.sha256((prev + json.dumps(entry, sort_keys=True, ensure_ascii=False)).encode()).hexdigest()


class Registry:
    def __init__(self, path: Path):
        self.path = Path(path)

    # ------------------------------------------------------------ storage
    def _load(self) -> dict[str, Any]:
        d = json.loads(self.path.read_text(encoding="utf-8")) if self.path.exists() else {"version": 1, "developers": [], "splits": {}, "log": []}
        prev, state = "", {}
        for e in d["log"]:
            body = {k: v for k, v in e.items() if k != "sha256"}
            if _h(prev, body) != e["sha256"]:
                raise SplitError("the registry log was altered")
            prev, state[e["split"]] = e["sha256"], e["to"]
        if state != {k: v["status"] for k, v in d["splits"].items()}:
            raise SplitError("split states do not match the log")
        return d

    @contextmanager
    def _edit(self):
        lk = self.path.with_suffix(".lock")
        try:
            fd = os.open(lk, os.O_CREAT | os.O_EXCL)
        except FileExistsError:
            raise SplitError(f"registry busy: {lk} exists") from None
        try:
            d = self._load()
            yield d
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(d, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
            os.replace(tmp, self.path)
        finally:
            os.close(fd)
            lk.unlink()

    @staticmethod
    def _log(d: dict[str, Any], split: str, to: str, **info: Any) -> None:
        e = {"at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "split": split, "to": to, **info}
        d["log"].append(e | {"sha256": _h(d["log"][-1]["sha256"] if d["log"] else "", e)})

    # ------------------------------------------------------------ use
    def get(self, name: str) -> Split:
        s = self._load()["splits"]
        if name not in s:
            raise SplitError(f"unknown split {name!r}")
        return Split(**s[name])

    def register(self, split: Split, who: str) -> None:
        """Add a set. A TEST or RESERVED set declared unopened may not overlap, in region and dates, one that was already looked at."""
        with self._edit() as d:
            if split.name in d["splits"]:
                raise SplitError(f"{split.name} is already registered")
            seen = [k for k, v in d["splits"].items() if split.overlaps(Split(**v)) and (v["status"] != "unopened" or v["role"] in {"DEV", "VALIDATION"})]
            if split.role in {"TEST", "RESERVED"} and split.status == "unopened" and seen:
                raise SplitError(f"{split.name} overlaps sets already used: {seen}")
            d["splits"][split.name] = asdict(split)
            self._log(d, split.name, split.status, who=who, purpose="register")

    def open(self, name: str, purpose: str, who: str, lock_sha256: str | None = None, env: Mapping[str, str] | None = None) -> Split:
        """Ask for a set. Must be called BEFORE reading it: the new state is written first, so a crash still counts as a look.

        exploratory: DEV and VALIDATION always; TEST becomes inspected and can never again confirm anything; RESERVED never.
        confirmatory: only TEST or RESERVED, unopened, with a verified lock; it becomes spent. RESERVED also needs the auditor's
        environment (HUMO_RESERVED_AUDIT=1, set by the auditor, never by development) and a person who is not a developer.
        """
        if purpose not in {"exploratory", "confirmatory"} or not who.strip():
            raise SplitError("purpose must be exploratory or confirmatory, and who is required")
        with self._edit() as d:
            if name not in d["splits"]:
                raise SplitError(f"unknown split {name!r}")
            s = d["splits"][name]
            if purpose == "confirmatory":
                if s["role"] not in {"TEST", "RESERVED"}:
                    raise SplitError(f"{name} is a {s['role']} set: it cannot support a confirmatory claim")
                if s["status"] != "unopened":
                    raise SplitError(f"{name} is {s['status']}: a confirmatory claim needs data nobody has looked at")
                if not lock_sha256:
                    raise SplitError("a confirmatory evaluation needs a verified pre-registration lock")
            if s["role"] == "RESERVED":
                if purpose == "exploratory":
                    raise SplitError(f"{name} is reserved: no exploratory use")
                if (os.environ if env is None else env).get("HUMO_RESERVED_AUDIT") != "1" or who.casefold() in {x.casefold() for x in d["developers"]}:
                    raise SplitError(f"{name} can only be opened by the independent auditor")
            to = "spent" if purpose == "confirmatory" else "inspected" if s["status"] == "unopened" else s["status"]
            s["status"] = to
            self._log(d, name, to, who=who, purpose=purpose, lock=lock_sha256)
            return Split(**s)

    def note_result(self, name: str, who: str, **result: Any) -> None:
        """Append an outcome (including a failure) to the log without changing the state."""
        with self._edit() as d:
            self._log(d, name, d["splits"][name]["status"], who=who, purpose="result", result=result)
