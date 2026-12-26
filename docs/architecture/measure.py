"""Measures the architecture from the source, without importing it: python docs/architecture/measure.py [package_dir]

`imports()` is also what tests/test_module_contracts.py uses to enforce the dependency rules.
"""
from __future__ import annotations

import ast
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "humo_platform"
ENTRY = ("humo_platform.cli", "humo_platform.territory.__main__")


def modules(root: Path = ROOT) -> dict[str, Path]:
    out = {}
    for p in sorted(root.rglob("*.py")):
        parts = (root.name, *p.relative_to(root).with_suffix("").parts)
        out[".".join(parts[:-1] if parts[-1] == "__init__" else parts)] = p
    return out


def imports(root: Path = ROOT) -> dict[str, set[str]]:
    """{module: internal modules it imports}, including imports inside functions and relative ones."""
    mods, out = modules(root), {}
    for name, p in mods.items():
        found = set()
        package = name if p.name == "__init__.py" else name.rpartition(".")[0]
        for n in ast.walk(ast.parse(p.read_text(encoding="utf-8"))):
            if isinstance(n, ast.Import):
                found |= {a.name for a in n.names}
            elif isinstance(n, ast.ImportFrom):
                base = package.rsplit(".", n.level - 1)[0] if n.level else ""
                full = ".".join(x for x in (base, n.module) if x)
                found |= {f"{full}.{a.name}" if f"{full}.{a.name}" in mods else full for a in n.names}
        out[name] = {f for f in found if f in mods and f != name}
    return out


def reachable(graph: dict[str, set[str]], start) -> set[str]:
    seen, todo = set(), list(start)
    while todo:
        m = todo.pop()
        if m in graph and m not in seen:
            seen.add(m)
            todo += graph[m]
    return seen


def cycles(graph: dict[str, set[str]]) -> list[list[str]]:
    reach = {m: reachable(graph, graph[m]) for m in graph}
    return sorted({tuple(sorted(b for b in graph if b in reach[a] and a in reach[b])) for a in graph if a in reach[a]})


def report(root: Path = ROOT) -> dict:
    mods, graph = modules(root), imports(root)
    trees = {m: ast.parse(p.read_text(encoding="utf-8")) for m, p in mods.items()}
    loc = {m: len(p.read_text(encoding="utf-8").splitlines()) for m, p in mods.items()}
    pkg = lambda m: m.split(".")[1] if m.count(".") >= 1 else m
    edges = Counter((pkg(a), pkg(b)) for a, bs in graph.items() for b in bs if pkg(a) != pkg(b))
    fan_in = Counter(b for bs in graph.values() for b in bs)
    functions, used, constants = [], Counter(), defaultdict(list)
    for m, t in trees.items():
        for n in ast.walk(t):
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
                functions.append((n.end_lineno - n.lineno + 1, f"{m}.{n.name}"))
            if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load):
                used[n.id] += 1
            elif isinstance(n, ast.Attribute):
                used[n.attr] += 1
        for n in t.body:
            for tgt in (n.targets if isinstance(n, ast.Assign) else [n.target] if isinstance(n, ast.AnnAssign) else []):
                if isinstance(tgt, ast.Name) and tgt.id.isupper():
                    constants[m].append(tgt.id)
    public = {(m, n.name) for m, t in trees.items() for n in t.body if isinstance(n, (ast.FunctionDef, ast.ClassDef))}
    live = reachable(graph, ENTRY)
    hashed = {k.value for n in ast.walk(trees["humo_platform.config"]) if isinstance(n, ast.FunctionDef) and n.name == "config_hash"
              for d in ast.walk(n) if isinstance(d, ast.Dict) for k in d.keys}
    pipeline = reachable(graph, ["humo_platform.pipeline"])
    return {
        "modules": len(mods), "lines": sum(loc.values()), "lines_reachable_from_cli": sum(loc[m] for m in live),
        "not_reachable_from_an_entry_point": sorted(f"{m} ({loc[m]})" for m in set(mods) - live if loc[m] > 5),
        "cycles": cycles(graph), "package_edges": {f"{a} -> {b}": n for (a, b), n in sorted(edges.items())},
        "fan_in_top": fan_in.most_common(6), "fan_out_top": sorted(((len(b), m) for m, b in graph.items()), reverse=True)[:6],
        "longest_functions": sorted(functions, reverse=True)[:10],
        "defined_and_never_used_in_the_package": sorted(f"{m}.{n}" for m, n in public if not used[n]),
        "config_hash_covers": sorted(hashed),
        "constants_reached_by_the_pipeline_outside_config_hash": {m: c for m, c in sorted(constants.items()) if m in pipeline and (".engine." in m or ".ingestion." in m)},
    }


if __name__ == "__main__":
    print(json.dumps(report(Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else ROOT), indent=1, ensure_ascii=False))
