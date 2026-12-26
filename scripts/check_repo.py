"""Repository checks that need no dependencies: frozen files, raw data and secrets. It never opens a reserved file.

  python scripts/check_repo.py                     # what is staged or committed
  python scripts/check_repo.py --base origin/main  # also every commit added since that revision
  python scripts/check_repo.py --update-lock       # only by decision of the project owner, never to silence a failure

Exit code: 0 nothing found, 1 problems found, 2 the check could not run.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from reserved import FROZEN, ROOT  # noqa: E402

LOCK = ROOT / "scripts/frozen_files.lock.json"
MAX_BYTES = 5_000_000
NOT_IN_GIT = re.compile(
    r"^data/raw/(?!\.gitkeep$)|^data/platform/(raw/|[^/]+\.(db|sqlite3?)$)|\.(parquet|gpkg|tiff?|jp2|nc|hdf5?|h5|sqlite3?|db|pkl|pem|p12|pfx)$"
    r"|(^|/)\.env(\.(?!example$|platform\.example$)[^/]*)?$|(^|/)(credentials|service_account)[^/]*\.json$", re.I)
SECRETS = {
    "FIRMS key in a URL": r"/api/(?:area|country|data_availability)/csv/(?i:[0-9a-f]{32})\b",
    "FIRMS or MAP key": r"(?i:(?:FIRMS_KEY|MAP_KEY)[\"']?\s*[=:]\s*[\"']?[0-9a-f]{32})\b",
    "Apify token": r"apify_api_[A-Za-z0-9]{20,}",
    "GitHub token": r"\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,})",
    "AWS key": r"\bAKIA[0-9A-Z]{16}\b",
    "Anthropic key": r"\bsk-ant-[A-Za-z0-9_\-]{20,}",
    "Google key": r"\bAIza[0-9A-Za-z_\-]{35}\b",
    "private key": r"-----BEGIN [A-Z ]*PRIVATE KEY-----",
    "database password": r"postgres(?:ql)?(?:\+\w+)?://[^\s:/@]+:(?!humo_dev_password@|humo@|postgres@|test@|ci@|hidden99@|\*{3}|\$|\{|<)[^\s:/@]{4,}@",
}
SECRET = re.compile("|".join(f"(?P<k{i}>{p})" for i, p in enumerate(SECRETS.values())))
# Names, not contents: git must not print a reserved file while the secrets are searched.
EXCLUDE = [":(exclude,icase)audit", ":(exclude,icase)data/raw", ":(exclude,icase)data/platform/raw", ":(exclude,icase)data/platform/derived",
           ":(exclude,icase)data/processed", ":(exclude,icase)docs/platform/OPERATIONS.md", ":(exclude,icase)docs/platform/REMEDIATION_LOG.md",
           ":(exclude,icase)docs/platform/VALIDATION_REPORT.md", ":(exclude,icase,glob)**/catalog_142_with_sites*",
           ":(exclude,icase,glob)**/catalog_status_v1_3_0_vs*", ":(exclude,icase,glob)**/prospective_validation_sample*"]


def git(*args: str) -> str:
    r = subprocess.run(["git", "-c", "core.quotepath=off", *args], cwd=ROOT, capture_output=True)
    if r.returncode not in (0, 1):  # 1 = `git grep` without matches
        raise RuntimeError(f"git {args[0]}: {r.stderr.decode('utf-8', 'replace').strip()}")
    return r.stdout.decode("utf-8", "replace")


def index() -> dict[str, str]:
    """path -> blob of what would be committed."""
    out = {}
    for line in filter(None, git("ls-files", "-s", "-z").split("\0")):
        meta, path = line.split("\t", 1)
        out[path] = meta.split()[1]
    return out


def sizes(blobs: list[str]) -> dict[str, int]:
    r = subprocess.run(["git", "cat-file", "--batch-check=%(objectname) %(objectsize)"], cwd=ROOT, input="\n".join(blobs).encode(), capture_output=True, check=True)
    return {a: int(b) for a, b in (x.split() for x in r.stdout.decode().splitlines()) if b.isdigit()}


def check_frozen(files: dict[str, str], lock: dict[str, str]) -> list[str]:
    bad = [f"frozen file {'deleted' if p not in files else 'modified'}: {p}" for p, b in lock.items() if files.get(p) != b]
    # New reports may be added under audit/ (the second independent audit). Nothing else may enter the frozen folders.
    return bad + [f"new file in a frozen location: {p}" for p in files if p not in lock and FROZEN.search(p) and not p.lower().startswith("audit/")]


def check_names(paths) -> list[str]:
    return [f"data or secret file that does not belong in Git: {p}" for p in sorted(paths) if NOT_IN_GIT.search(p)]


def secret_kind(line: str) -> str | None:
    m = SECRET.search(line)
    return list(SECRETS)[int(m.lastgroup[1:])] if m else None


def check_secrets_in_tree() -> list[str]:
    """Reports the file and the line number, never the value."""
    hits = []
    for row in git("grep", "--cached", "-nIE", "-e", "[0-9a-fA-F]{32}|sk-ant-|apify_api_|gh[pousr]_|github_pat_|AKIA|AIza|PRIVATE KEY|postgres", "--", ".", *EXCLUDE).splitlines():
        path, n, text = row.split(":", 2)
        if kind := secret_kind(text):
            hits.append(f"possible secret ({kind}): {path}:{n}")
    return hits


def check_history(base: str) -> list[str]:
    """A file or a secret added in one commit and removed in the next one is still published."""
    rng = f"{base}..HEAD"
    bad = [f"{x} (in a commit since {base[:12]})" for x in check_names({p for p in git("log", "--diff-filter=A", "--no-renames", "--name-only", "--format=", "-z", rng).replace("\n", "\0").split("\0") if p})]
    commit = path = ""
    for line in git("log", "-p", "-U0", "--no-color", "--no-ext-diff", "--format=commit %H", rng, "--", ".", *EXCLUDE).splitlines():
        if line.startswith("commit "):
            commit = line[7:19]
        elif line.startswith("+++ "):
            path = line[6:]
        elif line.startswith("+") and (kind := secret_kind(line)):
            bad.append(f"possible secret ({kind}): {path} in commit {commit}")
    return bad


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base", help="also check every commit since this revision")
    ap.add_argument("--update-lock", action="store_true")
    a = ap.parse_args(argv)
    try:
        files = index()
        if a.update_lock:
            lock = {p: b for p, b in sorted(files.items()) if FROZEN.search(p)}
            LOCK.write_text(json.dumps(lock, indent=0, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
            print(f"{LOCK.name}: {len(lock)} files")
            return 0
        lock = json.loads(LOCK.read_text(encoding="utf-8"))
        size = sizes(sorted(set(files.values())))
        big = [f"file over {MAX_BYTES // 10**6} MB: {p}" for p, b in files.items() if size.get(b, 0) > MAX_BYTES and p not in lock]
        bad = check_frozen(files, lock) + check_names(files) + big + check_secrets_in_tree()
        if a.base:
            bad += check_history(a.base)
    except (RuntimeError, OSError, ValueError, subprocess.CalledProcessError) as e:
        print(f"the check could not run: {e}", file=sys.stderr)
        return 2
    print("\n".join(dict.fromkeys(bad)) or f"repository check: ok ({len(files)} files, {len(lock)} frozen)")
    return int(bool(bad))


if __name__ == "__main__":
    raise SystemExit(main())
