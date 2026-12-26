"""Known sources: who they are, what they compile and whether they depend on satellites. Data in source_registry_v1.json."""
from __future__ import annotations

import json
import re
import unicodedata
from functools import lru_cache
from pathlib import Path
from typing import Any, Iterable, Optional

from humo_platform.evidence.model import canonical_url

REGISTRY_PATH = Path(__file__).with_name("source_registry_v1.json")


def _fold(text: str) -> str:
    t = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()
    return " ".join(re.findall(r"[a-z0-9.]+", t))


class SourceRegistry:
    def __init__(self, data: dict[str, Any]):
        self.version: str = data["version"]
        self.sources: dict[str, dict] = {s["source_id"]: s for s in data["sources"]}
        if len(self.sources) != len(data["sources"]):
            raise ValueError("duplicate source_id")
        self._alias = [(re.compile(rf"(?<![a-z0-9]){re.escape(_fold(a))}(?![a-z0-9])"), s["source_id"])
                       for s in data["sources"] for a in s["aliases"]]
        for s in data["sources"]:
            for up in s["compiles_from"]:
                if up not in self.sources:
                    raise ValueError(f"unknown upstream {up}")

    def resolve(self, name: str) -> tuple[frozenset[str], bool]:
        """Sources named in a free text, and whether EVERY '/'-separated part was recognised."""
        found, complete = set(), bool(name.strip())
        for part in name.split("/"):
            spans = [(m.span(), sid) for rx, sid in self._alias for m in rx.finditer(_fold(part))]
            # the most specific name wins: "SPMF Neuquen" is not also the "SPMF" of another province
            hits = {sid for (a, b), sid in spans if not any(c <= a and b <= d and (c, d) != (a, b) for (c, d), _ in spans)}
            found |= hits
            complete &= bool(hits)
        return frozenset(found), complete

    def by_url(self, url: Optional[str]) -> Optional[str]:
        """The only source that publishes on that host. None when several share it: the address does not say which one."""
        host = (canonical_url(url) or "/").split("/")[0]
        owners = [sid for sid, s in self.sources.items() if host and host in s["hosts"]]
        return owners[0] if len(owners) == 1 else None

    def upstream(self, ids: Iterable[str]) -> frozenset[str]:
        """The sources plus everything they compile from, transitively."""
        out, todo = set(), list(ids)
        while todo:
            sid = todo.pop()
            if sid not in out:
                out.add(sid)
                todo += self.sources[sid]["compiles_from"]
        return frozenset(out)

    def kind(self, sid: str) -> str:
        return self.sources[sid]["kind"]

    def satellite(self, sid: str) -> str:
        return self.sources[sid]["satellite_dependence"]


@lru_cache(maxsize=1)
def load_registry() -> SourceRegistry:
    return SourceRegistry(json.loads(REGISTRY_PATH.read_text(encoding="utf-8")))
