"""Which files are reserved or frozen, and the barrier that keeps test processes away from them. Standard library only.

The barrier prevents ACCIDENTS. It is not a security boundary: code that wants to get around it can. Known limits:
native readers not listed in NATIVE_READERS (pyarrow `FileSystemDataset.from_paths` among them), network (UNC) paths to this computer, hard links made outside the process, child processes that are not Python and
receive the path indirectly, Python children started with -I/-S or a custom environment, and `git` objects read through
a revision number instead of a path. Rules and procedure: docs/operations/RUNBOOK.md, section "Reserved data".
"""
from __future__ import annotations

import functools
import importlib
import os
import re
import sys
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[1]
AUDIT_VAR = "HUMO_RESERVED_AUDIT"
_TREE = r"(?:^|\.claude/worktrees/[^/]+/)"
# Reserved: holds the 64 events, or data of the same period, or text that describes them. Never opened outside the audit.
RESERVED = re.compile(
    r"data/(?:raw/firms|processed/(?:firms|sheets/focos)|platform/(?:raw|derived)(?:/|$)|platform/[^/]+\.(?:db|sqlite3?)(?:$|[^a-z]))"
    r"|catalog_142_with_sites|catalog_status_v1_3_0_vs|prospective_validation_sample"
    rf"|{_TREE}audit/|docs/platform/(?:operations|remediation_log|validation_report)\.md",
    re.I,
)
# Frozen: the published v1.3.x validation files. Readable, not modifiable.
FROZEN = re.compile(RESERVED.pattern + r"|data/platform/validation/v1_3(?:_1)?/", re.I)


def _norm(path: object) -> str | None:
    if isinstance(path, bytes):
        path = os.fsdecode(path)
    if not isinstance(path, (str, os.PathLike)):
        return None
    p = os.fsdecode(os.fspath(path))
    if p.lower().startswith("file:"):
        p = unquote(p[5:].split("?", 1)[0])
        p = p.lstrip("/") if re.match(r"/+[A-Za-z]:", p) else p
    return p


def _roots() -> tuple[str, ...]:
    """This checkout and the main one it is a worktree of: the reserved files exist in both."""
    out = [ROOT]
    git = ROOT / ".git"
    if git.is_file():
        gitdir = Path(git.read_text(encoding="utf-8").split(":", 1)[1].strip())
        out.append((ROOT / gitdir).resolve().parents[2])
    return tuple(str(r).replace("\\", "/").lower().rstrip("/") + "/" for r in out)


ROOTS = _roots()


def is_reserved(path: object) -> bool:
    """True when the path, or the file a link points to, is reserved in this repository. Temporary directories are not."""
    p = _norm(path)
    if not p or "\0" in p:
        return False
    for q in {os.path.abspath(p), os.path.realpath(p)}:
        q = q.replace("\\", "/").lower().removeprefix("//?/")
        for root in ROOTS:
            if q.startswith(root) and RESERVED.search(q[len(root):]):
                return True
    return False


def _deny(path: object) -> None:
    if is_reserved(path):
        raise PermissionError(f"reserved for the independent audit: {path}")


def _deny_native(path: object) -> None:
    """Native readers walk directories themselves, so a folder that contains reserved files is refused as well."""
    for p in path if isinstance(path, (list, tuple, set)) else [path]:
        _deny(p)
        q = _norm(p)
        inside = q and (os.path.abspath(q).replace("\\", "/").lower() + "/").startswith(ROOTS)
        if inside and os.path.isdir(q) and any(is_reserved(os.path.join(d, f)) for d, _, fs in os.walk(q) for f in fs):
            raise PermissionError(f"folder with files reserved for the independent audit: {p}")


# In a command line a path may follow a space, a quote, `=` or the colon of `git show REV:path`.
_IN_COMMAND = re.compile(RESERVED.pattern.replace(_TREE + "audit/", r"(?:^|[\s\"'=:(,/])audit/"), re.I)


def _deny_command(command: object) -> None:
    parts = [command] if isinstance(command, (str, bytes, os.PathLike)) else list(command or [])
    text = re.sub(r"/+", "/", " ".join(filter(None, map(_norm, parts))).replace("\\", "/")).lower()
    for root in ROOTS:
        text = text.replace(re.sub(r"/+", "/", root), "\0")
    # What is left of an absolute path is outside the repository, for example a temporary folder.
    text = re.sub(r"(?<![^\s\"'=(,])(?:[a-z]:)?/[^\s\"']*", "", text).replace("\0", " ")
    if _IN_COMMAND.search(text):
        raise PermissionError("the command names files reserved for the independent audit")


_LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1", "", None}


def _deny_network(host: object) -> None:
    h = host.decode() if isinstance(host, bytes) else host
    if isinstance(h, str) and h not in _LOCAL_HOSTS and not h.startswith("127."):
        raise PermissionError(f"tests must not use the network: {h}")


_PATH_EVENTS = {"open": 1, "sqlite3.connect": 1, "os.remove": 1, "os.truncate": 1, "os.rename": 2, "os.link": 2, "os.symlink": 2,
                "shutil.copyfile": 2, "shutil.move": 2, "_winapi.CopyFile2": 2, "_winapi.CreateFile": 1}
_COMMAND_EVENTS = {"subprocess.Popen": 1, "os.system": 0, "os.exec": 1, "os.posix_spawn": 1, "os.spawn": 2}


def _deny_attach(action: int, name: object, *_: object) -> int:
    """SQLite asks before each ATTACH. A name given as a parameter arrives empty and cannot be checked: it is refused."""
    return 1 if action == 24 and (name is None or is_reserved(name)) else 0


def _hook(event: str, args: tuple) -> None:
    if event in _PATH_EVENTS:
        for a in args[: _PATH_EVENTS[event]]:
            _deny(a)
    elif event in _COMMAND_EVENTS:
        _deny_command(args[_COMMAND_EVENTS[event]])
    elif event in ("socket.connect", "socket.sendto"):
        if isinstance(args[1], tuple) and args[1]:
            _deny_network(args[1][0])
    elif event in ("socket.getaddrinfo", "socket.gethostbyname"):
        _deny_network(args[0])


NATIVE_READERS = {
    "pyarrow": ("memory_map", "OSFile", "input_stream"),
    "pyarrow.parquet": ("read_table", "read_metadata", "read_schema", "ParquetFile.__init__", "ParquetDataset.__init__"),
    "pyarrow.dataset": ("dataset", "parquet_dataset"),
    "pyarrow.csv": ("read_csv", "open_csv"),
    "pyarrow.json": ("read_json",),
    "pyarrow.feather": ("read_table", "read_feather"),
    "pyogrio": ("read_dataframe", "read_arrow", "open_arrow", "read_info", "list_layers"),
    "pyogrio.raw": ("read", "read_arrow", "open_arrow"),
    "rasterio": ("open",),
}


def _wrap(owner: object, name: str) -> None:
    original = getattr(owner, name, None)
    if original is None or hasattr(original, "__reserved_guard__"):
        return
    skip = 1 if name == "__init__" else 0

    @functools.wraps(original)
    def guarded(*args, **kwargs):
        base = getattr(kwargs.get("filesystem"), "base_path", None)
        for a in args[skip:skip + 1]:
            if base and isinstance(a, (str, os.PathLike)):
                _deny_native(os.path.join(base, a))
        for a in (*args[skip:skip + 1], *kwargs.values()):
            if isinstance(a, (str, bytes, os.PathLike, list, tuple, set)):
                _deny_native(a)
        return original(*args, **kwargs)

    guarded.__reserved_guard__ = True
    setattr(owner, name, guarded)


def _guard_sqlite() -> None:
    """The audit hook sees the file a connection opens, not the ones it attaches later."""
    import sqlite3
    original = sqlite3.connect
    if hasattr(original, "__reserved_guard__"):
        return

    @functools.wraps(original)
    def connect(*args, **kwargs):
        c = original(*args, **kwargs)
        c.set_authorizer(_deny_attach)
        return c

    connect.__reserved_guard__ = True
    sqlite3.connect = sqlite3.dbapi2.connect = connect


def install(native: bool = True) -> None:
    """Install the barrier in this process and, through PYTHONPATH, in its Python children. It cannot be removed."""
    if os.getenv(AUDIT_VAR) == "1":
        return
    sys.addaudithook(_hook)
    _guard_sqlite()
    here = str(Path(__file__).resolve().parent / "_barrier")
    paths = os.environ.get("PYTHONPATH", "").split(os.pathsep)
    if here not in paths:
        os.environ["PYTHONPATH"] = os.pathsep.join([here, *filter(None, paths)])
    # GDAL has its own HTTP client: send it to a closed local port.
    os.environ.setdefault("GDAL_HTTP_PROXY", "127.0.0.1:9")
    if not native:
        return
    for module, names in NATIVE_READERS.items():
        try:
            mod = importlib.import_module(module)
        except ImportError:
            continue
        for name in names:
            owner, _, attr = name.rpartition(".")
            _wrap(getattr(mod, owner) if owner else mod, attr)
