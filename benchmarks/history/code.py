"""What the code says at each point in a project's history, searched the way an agent greps.

    index = CodeIndex(clone)          # a full bare clone, with file contents
    for commit, alive, renamed in replay(commits):
        ... index.score(description, "source") ...
        index.advance(commit["sha"])  # after using the commit, for every commit in order

The index keeps, for every .py file present, the identifiers its current content defines
(def and class names, module-level assigned names) and every identifier it uses, all
lower-cased. One `git log --raw` run gives each commit's new blob per changed path and one
long-lived `git cat-file --batch` process reads the blobs.
"""
from collections import defaultdict
import keyword
from math import log
import re
import subprocess
import sys

from benchmarks.history.episodes import kind
from benchmarks.history.recall import STOP, words

IDENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]{2,}")
USED = re.compile(rb"[a-z_][a-z0-9_]{2,}")                      # on lower-cased content
DEFINED = re.compile(rb"^[ \t]*(?:async[ \t]+)?(?:def|class)[ \t]+([a-z_][a-z0-9_]*)"
                     rb"|^([a-z_][a-z0-9_]*(?:[ \t]*,[ \t]*[a-z_][a-z0-9_]*)*)"
                     rb"[ \t]*(?::[^=\n]*)?=(?!=)", re.M)
KEYWORDS = {k.lower().encode() for k in keyword.kwlist}
REGULAR = ("100644", "100755")
EMPTY = frozenset()
DEFINED_WEIGHT = 3


def identifiers(content):
    """(defined, used) identifier sets of one file's bytes, lower-cased and interned."""
    text = content.lower()
    used = {sys.intern(t.decode()) for t in set(USED.findall(text))}
    defined = set()
    for name, names in DEFINED.findall(text):
        for t in (name,) if name else names.split(b","):
            t = t.strip()
            if len(t) >= 3 and t not in KEYWORDS:
                defined.add(sys.intern(t.decode()))
    return frozenset(defined & used), frozenset(used)


def query_tokens(text):
    """The description's code-like tokens: its words plus its raw identifiers, lower-cased."""
    found = {w for w in words(text) if len(w) >= 3}
    found.update(t.lower() for t in IDENT.findall(text))
    return found - STOP


def raw_log(clone):
    """[(sha, [(status, path, blob)])] for every non-merge commit oldest first, .py only."""
    out = subprocess.run(["git", "-C", clone, "log", "--reverse", "--no-merges", "--no-renames",
                          "--raw", "--no-abbrev", "--format=%H"],
                         capture_output=True, text=True, errors="replace", check=True).stdout
    commits = []
    for line in out.splitlines():
        if line.startswith(":"):
            meta, _, path = line.partition("\t")
            if not path.endswith(".py"):
                continue
            _, mode, _, blob, status = meta.split()
            if status[0] != "D" and mode not in REGULAR:  # a link or submodule: not code
                status = "D"
            commits[-1][1].append((status[0], sys.intern(path), blob))
        elif len(line) == 40:
            commits.append((line, []))
    return commits


class CodeIndex:
    def __init__(self, clone):
        self.clone = clone
        self.commits = raw_log(clone)
        self.where = {sha: i for i, (sha, _) in enumerate(self.commits)}
        self.done = 0
        self.files = {}                        # path -> (defined, used)
        self.defined = defaultdict(set)        # token -> paths that define it
        self.used = defaultdict(set)           # token -> paths that use it
        self.kinds = {}
        self.cat = None

    def close(self):
        if self.cat:
            self.cat.stdin.close()
            self.cat.wait()
            self.cat.stdout.close()
            self.cat = None

    def __del__(self):
        try:
            self.close()
        except Exception:
            pass

    def blob(self, sha):
        if self.cat is None:
            self.cat = subprocess.Popen(["git", "-C", self.clone, "cat-file", "--batch"],
                                        stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        self.cat.stdin.write(sha.encode() + b"\n")
        self.cat.stdin.flush()
        header = self.cat.stdout.readline().split()
        if len(header) != 3:                   # "<sha> missing": not in this clone
            return None
        data = self.cat.stdout.read(int(header[2]))
        self.cat.stdout.read(1)
        return data

    def advance(self, sha):
        """Apply every commit up to and including sha. Commits that episodes.read skipped
        are applied on the way, so the index matches the files after sha."""
        stop = self.where[sha]
        if stop < self.done:
            raise ValueError(f"{sha} was already applied")
        for i in range(self.done, stop + 1):
            for status, path, blob in self.commits[i][1]:
                content = None if status == "D" else self.blob(blob)
                if content is None:            # deleted, or its blob is not in the clone
                    self._set(path, None)
                else:                          # A, M, T; a never-seen M is an add
                    self._set(path, identifiers(content))
        self.done = stop + 1

    def _set(self, path, new):
        """Replace a file's identifiers with new = (defined, used), or drop it with None."""
        old_defined, old_used = self.files.pop(path, (EMPTY, EMPTY))
        defined, used = new or (EMPTY, EMPTY)
        for index, before, after in ((self.defined, old_defined, defined),
                                     (self.used, old_used, used)):
            for t in before - after:
                holders = index[t]
                holders.discard(path)
                if not holders:
                    del index[t]
            for t in after - before:
                index[t].add(path)
        if new is not None:
            self.files[path] = new

    def kind(self, path):
        k = self.kinds.get(path, 0)
        if k == 0:
            k = self.kinds[path] = kind(path)
        return k

    def score(self, text, wanted):
        """Files of kind wanted that share the description's tokens, each token weighted by
        rarity across all .py files, a definition worth three times a mere use."""
        n = len(self.files)
        scores = defaultdict(float)
        for t in query_tokens(text):
            users = self.used.get(t)
            if not users:
                continue
            idf = log(n / len(users))
            if idf <= 0:
                continue
            for p in users:
                if self.kind(p) == wanted:
                    scores[p] += idf
            for p in self.defined.get(t, ()):
                if self.kind(p) == wanted:
                    scores[p] += (DEFINED_WEIGHT - 1) * idf
        return {p: s for p, s in scores.items() if s > 0}
