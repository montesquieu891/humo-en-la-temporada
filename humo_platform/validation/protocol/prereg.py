"""Pre-registration lock: hashes of protocol, code and configuration, checked right before a confirmatory evaluation.

It proves that what runs is what was registered. It does not prove that nobody looked at the data: that rests on custody.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path
from typing import Any, Sequence

RULE_KEYS = {"metric", "threshold", "direction"}


class LockError(RuntimeError):
    pass


def file_sha256(path: Path) -> str:
    """Text files are hashed with LF line endings, so a Windows checkout gives the same value."""
    b = Path(path).read_bytes()
    return hashlib.sha256(b if b"\0" in b[:8192] else b.replace(b"\r\n", b"\n")).hexdigest()


def _digest(o: Any) -> str:
    return hashlib.sha256(json.dumps(o, sort_keys=True, ensure_ascii=False, allow_nan=False).encode()).hexdigest()


def make_lock(out: Path, *, root: Path, split: str, hypothesis: str, protocol: str, code: Sequence[str], config: dict[str, Any], rule: dict[str, Any],
              data: Sequence[str] = ()) -> dict[str, Any]:
    """Write a lock. `protocol`, `code` and `data` are paths relative to `root`. Refuses to overwrite: an amended plan is a new lock."""
    if set(rule) != RULE_KEYS or rule["direction"] not in {"ge", "le"}:
        raise LockError(f"the decision rule needs exactly {sorted(RULE_KEYS)}")
    if not hypothesis.strip() or not code:
        raise LockError("hypothesis and code are required")
    if Path(out).exists():
        raise LockError(f"{out} exists; register an amendment as a new lock")
    body = {"lock_version": 1, "split": split, "hypothesis": hypothesis, "rule": rule, "config": config,
            "files": {str(p).replace("\\", "/"): file_sha256(Path(root) / p) for p in sorted({protocol, *code, *data})}, "protocol": protocol}
    lock = body | {"sha256": _digest(body)}
    Path(out).write_text(json.dumps(lock, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    return lock


def _git(root: Path, *a: str) -> str:
    r = subprocess.run(["git", "-C", str(root), *a], capture_output=True, text=True)
    if r.returncode:
        raise LockError(f"git {a[0]}: {r.stderr.strip()}")
    return r.stdout.strip()


def verify_lock(path: Path, *, root: Path, split: str, config: dict[str, Any], require_commit: bool = True) -> dict[str, Any]:
    """Fail if the lock, any registered file or the configuration changed, or if the lock was not committed beforehand."""
    lock = json.loads(Path(path).read_text(encoding="utf-8"))
    body = {k: v for k, v in lock.items() if k != "sha256"}
    if _digest(body) != lock.get("sha256"):
        raise LockError("the lock file was edited")
    if lock["split"] != split:
        raise LockError(f"the lock is for split {lock['split']!r}, not {split!r}")
    if _digest(config) != _digest(lock["config"]):
        raise LockError("the configuration differs from the registered one")
    bad = [p for p, h in lock["files"].items() if not (Path(root) / p).is_file() or file_sha256(Path(root) / p) != h]
    if bad:
        raise LockError(f"changed or missing since registration: {bad}")
    if require_commit:
        rel = [str(Path(path).resolve().relative_to(Path(root).resolve())), *lock["files"]]
        _git(root, "ls-files", "--error-unmatch", "--", *rel)
        if _git(root, "status", "--porcelain", "--", *rel):
            raise LockError("the lock or a registered file has uncommitted changes")
        lock["commit"] = _git(root, "log", "-1", "--format=%H", "--", rel[0])
    return lock
