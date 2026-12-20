"""Replay boolean syntax audits on public pins; never execute imported projects."""
import argparse
import ast
from collections import defaultdict
from dataclasses import dataclass
import io
import json
from pathlib import Path, PurePosixPath
import re
import sys
import tarfile
from urllib.request import urlopen

GRAMMARS = (7, 8, 9, 10, 11)
POLICIES = ("native", "smallest", "largest", "history-role", "history-context")


@dataclass(frozen=True)
class File:
    path: str
    role: str
    size: int
    failed: bool


def role(path):
    parts = PurePosixPath(path).parts
    if set(parts[:-1]) & {"tests", "test"} or parts[-1].startswith("test_"):
        return "test"
    if set(parts[:-1]) & {"examples", "example", "docs", "benchmarks"}:
        return "example"
    if len(parts) == 1 or set(parts[:-1]) & {"tools", "scripts", ".github"}:
        return "tool"
    return "library"


def read_archive(repo, sha, cache):
    if not re.fullmatch(r"[\w.-]+/[\w.-]+", repo) or not re.fullmatch(r"[a-f0-9]{40}", sha):
        raise ValueError("expected a GitHub repo and pinned commit SHA")
    local = cache / (sha + ".tar.gz")
    if local.is_file():
        data = local.read_bytes()
    else:
        with urlopen(f"https://codeload.github.com/{repo}/tar.gz/{sha}", timeout=30) as r:
            data = r.read(32_000_001)
        if len(data) > 32_000_000:
            raise ValueError("archive exceeded limit")
        local.write_bytes(data)
    sources = []
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as archive:
        for member in archive:
            _, _, path = member.name.partition("/")
            parts = PurePosixPath(path).parts
            if (not member.isfile() or not path.endswith(".py") or member.size > 1_000_000
                    or set(parts[:-1]) & {"fixtures", "testdata", "_vendor", "vendor"}):
                continue
            sources.append((path, archive.extractfile(member).read()))
    if not sources:
        raise ValueError(f"no Python files for {repo}")
    return sources


def record(sources, grammar):
    trial = []
    for path, source in sources:
        try:
            ast.parse(source, filename=path, feature_version=(3, grammar))
        except SyntaxError:
            failed = True
        else:
            failed = False
        trial.append(File(path, role(path), len(source), failed))
    return trial


def fit(corpus, excluded_owner):
    stats = defaultdict(lambda: [0, 0])
    for (repo, grammar), files in corpus.items():
        if repo.split("/")[0] == excluded_owner:
            continue
        for item in files:
            for key in ((item.role,), (item.role, grammar)):
                stats[key][0] += item.failed
                stats[key][1] += 1
    return stats


def ranking(policy, grammar, stats, item):
    cost = max(1024, item.size)
    if policy == "native":
        return (item.path,)
    if policy in ("smallest", "largest"):
        return (item.size * (1 if policy == "smallest" else -1), item.path)
    fails, trials = stats.get((item.role,), (0, 0))
    prior = (fails + 1) / (trials + 2)
    if policy == "history-context":
        fails, trials = stats.get((item.role, grammar), (0, 0))
        prior = (fails + 4 * prior) / (trials + 4)
    return (-prior / cost, item.path)


def replay(files, policy, grammar, stats):
    count = size = 0
    for item in sorted(files, key=lambda row: ranking(policy, grammar, stats, row)):
        count += 1
        size += item.size
        if item.failed:
            return False, count, size
    return True, count, size


def run(pins, cache, *, library_only=False):
    corpus = {}
    for repo, pin in pins.items():
        sources = read_archive(repo, pin["sha"], cache)
        if library_only:
            sources = [(path, data) for path, data in sources if role(path) == "library"]
        if not sources:
            raise ValueError(f"no eligible Python files for {repo}")
        for grammar in GRAMMARS:
            corpus[repo, grammar] = record(sources, grammar)
    by_owner = {repo.split("/")[0]: fit(corpus, repo.split("/")[0]) for repo in pins}
    rows = []
    for (repo, grammar), files in sorted(corpus.items()):
        truth = not any(item.failed for item in files)
        stats = by_owner[repo.split("/")[0]]
        verdicts = {p: replay(files, p, grammar, stats) for p in POLICIES}
        if not all(v[0] == truth for v in verdicts.values()):
            raise RuntimeError("a policy changed the verdict")
        rows.append({"repository": repo, "grammar": grammar, "passes": truth,
                     "eligible_files": len(files), "policies": {
                         k: {"files": v[1], "bytes": v[2]} for k, v in verdicts.items()
                     }})
    return {"python": sys.version.split()[0], "library_only": library_only, "trials": rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, default=Path(".atlas/corpus"))
    parser.add_argument("--pins", type=Path,
                        default=Path(__file__).with_name("check_order_corpus.json"))
    parser.add_argument("--library-only", action="store_true")
    args = parser.parse_args()
    args.cache.mkdir(parents=True, exist_ok=True)
    output = run(json.loads(args.pins.read_text()), args.cache, library_only=args.library_only)
    print(json.dumps(output, indent=2))


if __name__ == "__main__":
    main()
