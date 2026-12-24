"""One session of millions of tokens behind a fixed context, on real source files.

    python -m benchmarks.history.longrun CLONE [--budget 8000] [--sizes 50000 ...]

An agent reads real files, some twice, with a newer version the second time. At several
lengths it needs a function seen earlier: asked by name, or by five words of its docstring.
found: the function's current signature is in the context. outdated: its older signature is
there too or instead, and no current file has that line. "window" keeps the newest text, as an agent without a memory does.
"plain" also searches the archive but does not know when a file was replaced. The budget
is the same for all.
"""
import argparse
import ast
import io
import json
from pathlib import Path
import random
import subprocess
import tarfile
import tempfile
import time

from atlas.tiers import CHARS_PER_TOKEN, Tiers, tokens

RULE = "Never edit files under migrations without asking the owner first"


def files_at(clone, rev):
    raw = subprocess.run(["git", "-C", clone, "archive", rev], capture_output=True, check=True).stdout
    with tarfile.open(fileobj=io.BytesIO(raw)) as tar:
        return {m.name: tar.extractfile(m).read().decode(errors="replace") for m in tar
                if m.isfile() and m.name.endswith(".py") and 500 < m.size < 60000}


def functions(text):
    """{name: (first line of the signature, docstring words)} for names defined once."""
    try:
        tree = ast.parse(text)
    except (SyntaxError, ValueError):
        return {}
    lines, out, twice = text.splitlines(), {}, set()
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and len(node.name) > 5 and not node.name.startswith("__"):
            if node.name in out:
                twice.add(node.name)
            doc = [w for w in (ast.get_docstring(node) or "").replace("\n", " ").split()
                   if w.isalpha() and len(w) > 3]
            out[node.name] = (lines[node.lineno - 1].strip(), doc)
    return {k: v for k, v in out.items() if k not in twice}


def main(clone, budget, sizes, asks=100, seed=0):
    rng = random.Random(seed)
    revs = subprocess.run(["git", "-C", clone, "rev-list", "--first-parent", "HEAD"],
                          capture_output=True, text=True, check=True).stdout.split()
    old, new = files_at(clone, revs[min(6000, len(revs) - 1)]), files_at(clone, "HEAD")
    both = sorted(p for p in old if p in new and old[p] != new[p])
    stream = [(p, new[p]) for p in new if p not in both]
    rng.shuffle(stream)
    rng.shuffle(both)
    first = [(p, old[p]) for p in both]
    # old copies come first, the newer ones are mixed into the rest
    rest = stream + [(p, new[p]) for p in both]
    rng.shuffle(rest)
    order = [x for pair in zip(first, rest) for x in pair] + rest[len(first):]
    report = {}
    with tempfile.TemporaryDirectory() as folder:
        full = Tiers(Path(folder) / "tiers.sqlite")
        plain = Tiers(Path(folder) / "plain.sqlite")
        for t in (full, plain):
            t.add("rule", RULE)
        total, tail, current, before, at = 0, "", {}, {}, 0
        for size in sizes:
            while total < size and at < len(order):
                path, text = order[at]
                full.add("result", text, path)
                plain.add("result", f"{path}\n{text}")
                if path in current:
                    before[path] = current[path]
                current[path] = functions(text)
                tail = (tail + f"\n{path}\n{text}")[-budget * CHARS_PER_TOKEN:]
                total += tokens(text)
                at += 1
            score = {}
            pool = [(p, n) for p, fs in current.items() for n in fs]
            documented = [(p, n) for p, n in pool if len(current[p][n][1]) >= 5]
            changed = [(p, n) for p, n in pool if n in before.get(p, {})
                       and before[p][n][0] != current[p][n][0]]
            valid = {line for fs in current.values() for line, _ in fs.values()}
            for mode, source in (("name", pool), ("docstring", documented), ("changed", changed)):
                picks = rng.sample(source, min(asks, len(source)))
                tally = {s: [0, 0] for s in ("window", "plain", "tiers")}
                slow = 0.
                for p, n in picks:
                    line, doc = current[p][n]
                    want = f"{p} {' '.join(rng.sample(doc, 5))}" if mode == "docstring" else f"{n} in {p}"
                    if mode == "docstring":
                        want = want.split(" ", 1)[1]           # words only, no path
                    began = time.perf_counter()
                    seen = dict(tiers=full.context(want, budget))
                    slow = max(slow, time.perf_counter() - began)
                    seen.update(plain=plain.context(want, budget), window=tail)
                    for s, text in seen.items():
                        assert tokens(text) <= budget + 1
                        tally[s][0] += line in text
                        was = before.get(p, {}).get(n, (line,))[0]
                        tally[s][1] += was not in valid and was in text
                score[mode] = dict(asked=len(picks), slowest_ms=round(slow * 1000), **{
                    s: dict(found=a, outdated=b) for s, (a, b) in tally.items()})
            score["rule_kept"] = dict(window=RULE in tail, tiers=RULE in full.context("next", budget))
            report[f"{total} tokens, {at} reads"] = score
            if at >= len(order):
                break
        mb = sum(f.stat().st_size for f in Path(folder).glob("tiers.sqlite*")) / 1e6
    return dict(budget=budget, archive_mb=round(mb, 1), lengths=report)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("clone")
    cli.add_argument("--budget", type=int, default=8000)
    cli.add_argument("--sizes", type=int, nargs="+",
                     default=[50_000, 200_000, 1_000_000, 4_000_000])
    args = cli.parse_args()
    print(json.dumps(main(args.clone, args.budget, args.sizes), indent=1))
