"""Run the frozen history benchmark on projects in other languages, without tuning.

    python -m benchmarks.history.polyglot HISTORIES [--only NAME ...] [--save DIR]

Only the language conventions change: which files count as source or tests, and which
words define a name in code search. Every setting, including the starting weights learned
on the Python development projects, is used as it was frozen.
"""
import argparse
import json
from pathlib import Path
import re
import sys

import benchmarks.history.code as code
import benchmarks.history.episodes as episodes
import benchmarks.history.learned as learned
import benchmarks.history.recall as recall

PROJECTS = ("gin", "cobra", "express", "axios", "prettier", "ripgrep", "serde", "gson", "jekyll")
SOURCE = re.compile(r"\.(go|js|mjs|cjs|ts|tsx|jsx|rs|java|kt|rb|php|c|cc|cpp|h|hpp|cs|swift|scala)$")
TEST = re.compile(r"(^|/)(tests?|testing|spec|specs|__tests__|test-?fixtures?)(/|$)|_test\.go$"
                  r"|\.(test|spec)\.[cm]?[jt]sx?$|(Test|Tests)\.(java|kt)$|_spec\.rb$|(^|/)test_[^/]*\.rb$"
                  r"|_test\.rb$|(^|/)src/test/")
SKIP = re.compile(r"(^|/)(docs?|examples?|benchmarks?|bench|vendor|node_modules|dist|website|"
                  r"\.github|ci|tools|scripts|build|site)(/|$)|\.d\.ts$|\.min\.js$")
DEFINED = re.compile(rb"^[ \t]*(?:export[ \t]+)?(?:pub(?:\([a-z]+\))?[ \t]+)?(?:async[ \t]+)?"
                     rb"(?:static[ \t]+)?(?:def|class|func|fn|function|struct|enum|trait|interface|"
                     rb"type|module|impl|const|let|var)[ \t]+(?:\([^)]*\)[ \t]*)?([a-z_][a-z0-9_]*)"
                     rb"|((?!))", re.M)      # code.identifiers expects a second group


def kind(path):
    if not SOURCE.search(path):
        return None
    if TEST.search(path):
        return "test"
    return None if SKIP.search(path) else "source"


def raw_log(clone):
    """code.raw_log, keeping these languages' source files instead of .py only."""
    import subprocess
    out = subprocess.run(["git", "-C", clone, "log", "--reverse", "--no-merges", "--no-renames",
                          "--raw", "--no-abbrev", "--format=%H"],
                         capture_output=True, text=True, errors="replace", check=True).stdout
    commits = []
    for line in out.splitlines():
        if line.startswith(":"):
            meta, _, path = line.partition("\t")
            if not SOURCE.search(path):
                continue
            _, mode, _, blob, status = meta.split()
            if status[0] != "D" and mode not in code.REGULAR:
                status = "D"
            commits[-1][1].append((status[0], sys.intern(path), blob))
        elif len(line) == 40:
            commits.append((line, []))
    return commits


def install():
    """Point every module of the frozen benchmark at these conventions."""
    for module in (episodes, recall, learned, code):
        module.kind = kind
    code.DEFINED = DEFINED
    code.raw_log = raw_log


if __name__ == "__main__":
    install()
    from benchmarks.history.code import CodeIndex
    from benchmarks.history.continual import run, summary, verdict
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("histories")
    cli.add_argument("--only", nargs="*")
    cli.add_argument("--save")
    cli.add_argument("--weights", default="benchmarks/history/start_weights.json")
    args = cli.parse_args()
    weights = json.loads(Path(args.weights).read_text())
    found = {}
    for name in args.only or PROJECTS:
        clone = f"{args.histories}/{name}.git"
        records, learned_weights = run(clone, weights, CodeIndex(clone))
        found[name] = records
        if args.save:
            Path(args.save).mkdir(parents=True, exist_ok=True)
            Path(args.save, f"{name}.json").write_text(json.dumps(dict(records=records,
                                                                        weights=learned_weights)))
        print(name, len(records), json.dumps(summary(records)), file=sys.stderr, flush=True)
    if not args.only:
        print(json.dumps(verdict(found), indent=1))
