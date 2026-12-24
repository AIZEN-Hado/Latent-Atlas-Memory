"""Does a digest keep what the agent needs from real, long test output?

    python -m benchmarks.digest.failures ROOT PROJECT [--runs 25]

A bug is planted in a real project and its real test suite is run as an agent would run it.
A separate machine-readable report (JUnit XML, or go test -json) says which tests failed and
why. Three facts are checked in each shortened text: the failing tests' names, their error
messages, and the file the bug is in. Every method gets the digest's exact length:
"ends" keeps the start and end, "tail" the end only. "claude" is what Claude Code really
shows after a failed command, up to three times longer than a digest. Runs with short output are not counted.
"""
import argparse
import ast
import json
from pathlib import Path
import random
import re
import subprocess
import tempfile
import xml.etree.ElementTree as ET

from atlas.digest import digest
from atlas.tiers import Tiers

SOURCES = {"flask": "src/flask", "click": "src/click", "jinja": "src/jinja2",
           "werkzeug": "src/werkzeug", "attrs": "src/attr", "more-itertools": "more_itertools",
           "pflag": ".", "mux": ".", "uuid": "."}
GO = {"pflag", "mux", "uuid"}


def py_mutants(path, rng):
    text = path.read_text()
    spots = []
    for node in ast.walk(ast.parse(text)):
        if isinstance(node, ast.Compare) and len(node.ops) == 1:
            swap = {ast.Eq: "!=", ast.NotEq: "==", ast.Lt: ">=", ast.Gt: "<=", ast.Is: "is not",
                    ast.IsNot: "is", ast.In: "not in", ast.NotIn: "in"}.get(type(node.ops[0]))
            if swap and node.lineno == node.end_lineno:
                spots.append((node, f"({ast.unparse(node.left)} {swap} "
                                    f"{ast.unparse(node.comparators[0])})"))
        elif isinstance(node, ast.Return) and node.value and node.lineno == node.end_lineno:
            spots.append((node, "return None"))
    if not spots:
        return None
    node, new = rng.choice(spots)
    lines = text.encode().split(b"\n")
    row = lines[node.lineno - 1]
    lines[node.lineno - 1] = row[:node.col_offset] + new.encode() + row[node.end_col_offset:]
    return b"\n".join(lines)


def go_mutants(path, rng):
    text = path.read_text()
    spots = [m for m in re.finditer(r" (==|!=|<|>|&&|\|\|) ", text)]
    if not spots:
        return None
    m = rng.choice(spots)
    new = {"==": "!=", "!=": "==", "<": ">=", ">": "<=", "&&": "||", "||": "&&"}[m.group(1)]
    return (text[:m.start(1)] + new + text[m.end(1):]).encode()


def shell(cmd, cwd):
    try:
        done = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, errors="replace",
                              timeout=150, env=None)
    except subprocess.TimeoutExpired:
        return None
    return done.stdout + done.stderr


def claude_code(text):
    """What Claude Code 2.1.358 shows the model when a command fails, found by running it:
    the first 30,000 characters, then only the first and last 5,000 of those."""
    text = "Exit code 1\n" + text
    if len(text) <= 10_000:
        return text
    text = text[:30_000 + 12]
    return text[:5000] + f"\n\n... [{len(text) - 10_000} characters truncated] ...\n\n" + text[-5000:]


def first_line(text):
    return next((x.strip() for x in (text or "").splitlines() if x.strip()), "")[:60]


def py_truth(root, folder):
    report = Path(folder, "report.xml")
    report.unlink(missing_ok=True)
    out = shell([f"{root}/bin/python", "-m", "pytest", "-q", "-p", "no:cacheprovider", "--timeout=20",
                 f"--junitxml={report}"], py_truth.cwd)
    if out is None or not report.exists():
        return None
    found = {}
    for case in ET.parse(report).iter("testcase"):
        for bad in [*case.findall("failure"), *case.findall("error")]:
            found[f"{case.get('classname')}.{case.get('name')}"] = (
                re.sub(r"\[.*", "", case.get("name") or ""), first_line(bad.get("message")))
    return found


def go_truth(cwd):
    out = shell(["go", "test", "-json", "./..."], cwd)
    found, said = {}, {}
    for line in (out or "").splitlines():
        try:
            e = json.loads(line)
        except ValueError:
            continue
        test = e.get("Test")
        if not test:
            continue
        if e["Action"] == "output":
            said.setdefault(test, []).append(e["Output"])
        elif e["Action"] == "fail":
            error = next((x for x in said.get(test, []) if re.search(r"\.go:\d+:", x)), "")
            found[test] = (test, first_line(re.sub(r"^\s*\S+\.go:\d+:\s*", "", error)))
    return found


def commands(name, env):
    py = f"{env}/bin/python"
    if name in GO:
        return {"go test": ["go", "test", "./..."], "go test -v": ["go", "test", "-v", "./..."]}
    if name == "more-itertools":
        return {"unittest": [py, "-m", "unittest"], "unittest -v": [py, "-m", "unittest", "-v"]}
    base = [py, "-m", "pytest", "-p", "no:cacheprovider", "--timeout=20"]
    return {"pytest": base, "pytest -v": base + ["-v"]}


def facts(text, failing, culprit):
    names = {n for n, _ in failing.values() if n}
    errors = {e for _, e in failing.values() if len(e) > 5}
    squeezed = " ".join(text.split())
    return dict(names=sum(n in text for n in names) / max(1, len(names)),
                any_name=float(any(n in text for n in names)),
                errors=sum(" ".join(e.split()) in squeezed for e in errors) / len(errors) if errors else None,
                culprit=float(culprit in text))


def main(root, name, runs, seed=0):
    rng, root = random.Random(f"{name}:{seed}"), Path(root)
    repo, env = root / name, root / f"env-{name}"
    go = name in GO
    py_truth.cwd = repo
    truth = (lambda folder: go_truth(repo)) if go else (lambda folder: py_truth(env, folder))
    files = [p for p in (repo / SOURCES[name]).rglob("*.go" if go else "*.py")
             if not re.search(r"_test\.go$|test|__init__|_compat|doc", p.relative_to(repo).as_posix())
             and p.stat().st_size > 800]
    files.sort()
    records, tries = [], 0
    with tempfile.TemporaryDirectory() as folder:
        clean = set(truth(folder) or {})
        while len(records) < runs and tries < runs * 8:
            tries += 1
            path = rng.choice(files)
            before = path.read_bytes()
            try:
                after = (go_mutants if go else py_mutants)(path, rng)
                if after is None:
                    continue
                path.write_bytes(after)
                failing = truth(folder)
                failing = {k: v for k, v in (failing or {}).items() if k not in clean}
                if not failing:
                    continue
                label, command = rng.choice(sorted(commands(name, env).items()))
                full = shell(command, repo)
            except SyntaxError:
                continue
            finally:
                path.write_bytes(before)
            short = full and digest(full, 1)
            if not short:
                continue
            n = len(short)
            tiers = Tiers(":memory:")
            tiers.add("result", full, label)
            looked = [(t, e) for t, e in failing.values() if t and len(e) > 5][:5]
            opened = [any(" ".join(e.split()) in " ".join(b.split()) for *_, b in tiers.search(f"{t} {e}"))
                      for t, e in looked]
            texts = dict(digest=short, ends=full[:n // 2] + full[-n // 2:], tail=full[-n:], full=full,
                         claude=claude_code(full))
            records.append(dict(command=label, failing=len(failing), size=len(full), short=n,
                                file=path.relative_to(repo).as_posix(),
                                archive=sum(opened) / len(opened) if opened else None,
                                **{k: facts(t, failing, path.name) for k, t in texts.items()}))
    return records


def mean(values):
    values = [v for v in values if v is not None]
    return round(sum(values) / len(values), 3) if values else None


def summary(records):
    return dict(runs=len(records), shrink=round(1 - sum(r["short"] for r in records) /
                                               max(1, sum(r["size"] for r in records)), 3),
                claude_size=mean([len(claude_code("x" * r["size"])) for r in records]),
                digest_size=mean([r["short"] for r in records]),
                median_full=sorted(r["size"] for r in records)[len(records) // 2] if records else 0,
                archive=mean([r["archive"] for r in records]),
                **{m: {f: mean([r[m][f] for r in records]) for f in ("names", "any_name", "errors", "culprit")}
                   for m in ("digest", "claude", "ends", "tail", "full")})


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("root")
    cli.add_argument("project")
    cli.add_argument("--runs", type=int, default=25)
    args = cli.parse_args()
    found = main(args.root, args.project, args.runs)
    print(json.dumps(dict(summary=summary(found), records=found), indent=1))
