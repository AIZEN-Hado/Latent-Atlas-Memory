"""Controlled indirect-regression routing on real, pinned Click source."""
import ast
from collections import Counter
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from tools.restart_click_pilot import REV, SOURCE, TASKS, check, patched, source_archive

HELPER = "src/click/_compat.py"
MODULES = {"formatting": SOURCE, "_compat": HELPER}
HELPER_KEY = ("_compat", "term_len")
ARMS = ("fixed", "text-direct", "ast-direct", "dependency", "declared", "broad-first")


def functions(source):
    return {node.name: node for node in ast.parse(source).body if isinstance(node, ast.FunctionDef)}


def tokens(source, ast_only):
    return {name: (ast.dump(node, include_attributes=False) if ast_only else
                   ast.get_source_segment(source, node))
            for name, node in functions(source).items()}


def footprint(before, after, ast_only):
    changed = set()
    for module in MODULES:
        old, new = tokens(before[module], ast_only), tokens(after[module], ast_only)
        changed.update((module, name) for name in old.keys() | new.keys()
                       if old.get(name) != new.get(name))
    return changed


def graph(sources):
    """Model direct function calls and explicit relative imports in two files."""
    nodes = {name: functions(text) for name, text in sources.items()}
    edges = {}
    for module, source in sources.items():
        imported = {}
        for node in ast.parse(source).body:
            if isinstance(node, ast.ImportFrom) and node.level == 1 and node.module in nodes:
                imported.update({n.asname or n.name: (node.module, n.name) for n in node.names
                                 if n.name in nodes[node.module]})
        for name, body in nodes[module].items():
            # This is a fixture-specific overapproximation, not a complete
            # analysis of Python dispatch or transitive environment inputs.
            deps = set()
            for node in ast.walk(body):
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                    called = node.func.id
                    if called in nodes[module]:
                        deps.add((module, called))
                    elif called in imported:
                        deps.add(imported[called])
            edges[module, name] = deps
    return edges


def reachable(edges, key):
    seen, todo = set(), [key]
    while todo:
        item = todo.pop()
        if item not in seen:
            seen.add(item)
            todo.extend(edges.get(item, ()))
    return seen


def signature(sources):
    digest = sha256()
    for name, source in sorted(sources.items()):
        digest.update(name.encode() + b"\0" + sha256(source.encode()).digest())
    return digest.hexdigest()


def route(arm, order, prior, current, receipt, broad):
    if arm in ("dependency", "declared", "broad-first") and broad:
        return order, 3
    if arm in ("fixed", "broad-first") or receipt != signature(prior):
        return order[:1], 2
    changed = footprint(prior, current, ast_only=arm != "text-direct")
    candidates = []
    g = graph(prior) if arm == "dependency" else {}
    for name in order:
        root = ("formatting", name)
        keys = {root}
        if arm == "dependency":
            keys = reachable(g, root)
        elif arm == "declared" and name == "measure_table":
            keys.add(HELPER_KEY)
        if keys & changed:
            candidates.append(name)
    return (tuple(candidates) if len(candidates) == 1 else order[:1]), 3


def helper_bug(source):
    clean = "return len(strip_ansi(x))"
    if source.count(clean) != 1:
        raise ValueError("unexpected helper anchor")
    return source.replace(clean, "return len(x)", 1)


def run(cache):
    upstream = source_archive(cache)
    baseline = {module: upstream[path].decode() for module, path in MODULES.items()}
    row, width = TASKS
    indirect = {**baseline, "_compat": helper_bug(baseline["_compat"])}
    direct = {**baseline, "formatting": patched(baseline["formatting"], row, row.mutation)}
    cosmetic_expr = 'row + (("",) * (col_count - len(row)))'
    decoy = patched(baseline["formatting"], row, cosmetic_expr)
    both = {**indirect, "formatting": direct["formatting"]}
    fresh_confounded = {**indirect, "formatting": decoy}

    with TemporaryDirectory() as tmp:
        root = Path(tmp)

        def oracle(label, sources):
            folder = root / label
            folder.mkdir()
            files = {**upstream, HELPER: sources["_compat"].encode()}
            return {t.function for t in TASKS if not all(check(
                files, folder / t.function, sources["formatting"], t, t.hidden))}

        if oracle("pinned-clean", baseline) or oracle("cosmetic-control", {**baseline, "formatting": decoy}):
            raise RuntimeError("known-clean control failed")
        clean = signature(baseline)
        rows = []
        for case, earlier, changed, receipt, expected in (
            ("fresh-direct", baseline, direct, clean, {row.function}),
            ("fresh-helper-only", baseline, indirect, clean, {width.function}),
            ("helper-and-cosmetic", baseline, fresh_confounded, clean, {width.function}),
            ("preexisting-helper", indirect, fresh_confounded, clean, {width.function}),
            ("two-regressions", baseline, both, clean, {row.function, width.function}),
        ):
            failed = oracle(case, changed)
            if failed != expected:
                raise RuntimeError(f"independent behavior check failed to establish {case}")
            for reversed_order, broad in product((False, True), repeat=2):
                order = tuple(t.function for t in TASKS)
                if reversed_order:
                    order = tuple(reversed(order))
                for arm in ARMS:
                    picked, cost = route(arm, order, earlier, changed, receipt, broad)
                    rows.append({"case": case, "broad_affordable": broad, "arm": arm,
                                 "found": len(failed.intersection(picked)),
                                 "possible": len(failed), "cost": cost})
    summary = {}
    for row in rows:
        c = summary.setdefault(f"{row['case']}/broad={row['broad_affordable']}", {}) \
            .setdefault(row["arm"], Counter())
        c.update({k: row[k] for k in ("found", "possible", "cost")})
    return {"pin": REV, "assigned_cost_units": True, "summary": summary}


if __name__ == "__main__":
    print(json.dumps(run(Path(".atlas/corpus")), indent=2))
