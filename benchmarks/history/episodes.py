"""Past bug fixes in a real project, replayed as coding sessions in time order.

A session is a commit that changed at least one source file and at least one test file,
and at most five source files: a focused fix with its regression test. Its description is
the commit message. Its answer is the files it changed. Only commit metadata and file
lists are read, so a bare clone without file contents is enough.
"""
import re
import subprocess

RECORD, FIELD = "\x1e", "\x1f"
TEST = re.compile(r"(^|/)(tests?|testing)(/|$)|(^|/)test_[^/]*\.py$|_tests?\.py$|(^|/)conftest\.py$")
SKIP = re.compile(r"(^|/)(docs?|doc_src|examples?|benchmarks?|asv_bench|release|changelog\.d|"
                  r"\.github|ci|tools|scripts|build_tools)(/|$)")


def kind(path):
    if not path.endswith(".py"):
        return None
    if TEST.search(path):
        return "test"
    if SKIP.search(path):
        return None
    return "source"


def read(clone):
    """Every non-merge commit, oldest first: (sha, time, subject, body, [(status, path)])."""
    out = subprocess.run(["git", "-C", clone, "log", "--reverse", "--no-merges", "--no-renames",
                          "--name-status", f"--format={RECORD}%H{FIELD}%at{FIELD}%s{FIELD}%b{FIELD}"],
                         capture_output=True, text=True, errors="replace", check=True).stdout
    commits = []
    for block in out.split(RECORD)[1:]:
        if block.count(FIELD) < 4:       # a stray separator inside a message
            continue
        sha, at, subject, rest = block.split(FIELD, 3)
        body, _, files = rest.partition(FIELD)
        changes = []
        for line in files.strip().splitlines():
            parts = line.split("\t")
            if len(parts) == 2:
                changes.append((parts[0][0], parts[1]))
        commits.append(dict(sha=sha, time=int(at), subject=subject.strip(), body=body.strip(),
                            changes=changes))
    return commits


def replay(commits):
    """Walk the history once, oldest first. Yields (commit, alive, renamed) before applying
    each commit: alive is the set of files present then and renamed maps moved paths.
    Both are live objects that change as the walk goes on, so use them before resuming."""
    alive, renamed = set(), {}
    for commit in commits:
        added = [p for s, p in commit["changes"] if s == "A"]
        deleted = [p for s, p in commit["changes"] if s == "D"]
        changed = [p for s, p in commit["changes"] if s in "AM"]
        source = [p for p in changed if kind(p) == "source" and p in alive]
        tests = [p for p in changed if kind(p) == "test"]
        commit["session"] = bool(source) and bool(tests) and len(source) <= 5
        commit["source"], commit["tests"] = source, tests
        yield commit, alive, renamed
        for old in deleted:              # a delete and an add of the same file name: a move
            same = [p for p in added if p.rsplit("/", 1)[-1] == old.rsplit("/", 1)[-1]]
            if len(same) == 1:
                renamed[old] = same[0]
        alive.update(added)
        alive.difference_update(deleted)
