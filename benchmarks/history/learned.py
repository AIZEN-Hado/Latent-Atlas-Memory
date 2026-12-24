"""A memory that learns, per project and as it is used, how to rank files.

At each session it scores candidate files on a few signals (similar past sessions, path
match, code match when available, how often and how recently a file changed, tests changed
together with its top source files) and combines them with a logistic model. After the
session the real answer is known, so the model takes one learning step on it. Nothing
crosses sessions except what earlier sessions taught it. Starting weights come from the
development projects only.

Two description modes: "full" uses the commit message as it is. "blind" removes every word
that names a file or looks like code (identifiers with _ or ., CamelCase, words with digits,
anything in backticks or followed by brackets, and every word that occurs in a file path).
"""
from collections import defaultdict
from math import exp, log
import re

from benchmarks.history.episodes import kind
from benchmarks.history.recall import (K, co_changed, follow, path_search, top, votes, words)

CODE = re.compile(r"`[^`]*`|\b\w+\([^)]*\)|\b\w*[_.]\w+\b|\b[a-z]+[A-Z]\w*\b|\b[A-Z][a-z]+[A-Z]\w*\b"
                  r"|\b\w*\d\w*\b|#\d+")
FEATURES = ("bias", "memory", "memory_rank", "path", "path_rank", "code", "code_rank",
            "changes", "recency", "cochange", "first_neighbour", "lexicon", "lexicon_rank")


class Lexicon:
    """Which plain words point to which files in this project, learned from its sessions:
    the share of past sessions mentioning a word that changed each file."""
    def __init__(self):
        self.sessions, self.with_word, self.pairs = 0, defaultdict(int), defaultdict(lambda: defaultdict(int))

    def learn(self, text, files):
        self.sessions += 1
        for w in set(words(text)):
            self.with_word[w] += 1
            for f in files:
                self.pairs[w][f] += 1

    def score(self, text, alive, renamed, follow):
        out = defaultdict(float)
        for w in set(words(text)):
            n = self.with_word.get(w, 0)
            if not n or n > .2 * self.sessions:      # too rare to know or too common to help
                continue
            weight = log(self.sessions / n)
            for f, c in self.pairs[w].items():
                f = follow(f, renamed, alive)
                if f:
                    out[f] += weight * c / (n + 2)
        return out


def blind(text, project):
    """Only plain-language words, none that name a file or look like code."""
    text = CODE.sub(" ", text)
    named = project.by_word
    kept = [w for w in re.findall(r"[A-Za-z]+", text) if w.lower() not in named]
    return " ".join(kept)


def ranks(scores):
    order = sorted(scores.items(), key=lambda x: (-x[1], x[0]))
    return {p: 1 / (1 + i) for i, (p, _) in enumerate(order)}


def normed(scores):
    peak = max(scores.values(), default=0) or 1
    return {p: s / peak for p, s in scores.items()}


class Ranker:
    """Online logistic regression over candidate files."""
    def __init__(self, weights=None, rate=.05, l2=1e-4):
        self.w = dict(weights or {f: 0. for f in FEATURES})
        self.rate, self.l2 = rate, l2

    def predict(self, x):
        z = sum(self.w.get(f, 0.) * v for f, v in x.items())
        return 1 / (1 + exp(-max(-30, min(30, z))))

    def learn(self, rows):
        """rows: [(features, label)]. One pass, positives and negatives balanced."""
        pos = sum(1 for _, y in rows if y) or 1
        neg = len(rows) - pos or 1
        for x, y in rows:
            g = (self.predict(x) - y) * (.5 / pos if y else .5 / neg) * len(rows)
            for f, v in x.items():
                self.w[f] = self.w.get(f, 0.) - self.rate * (g * v + self.l2 * self.w.get(f, 0.))


def candidates(project, text, wanted, alive, renamed, step, code=None, picked=(), lexicon=None):
    signals = {"memory": votes(project, text, wanted, renamed, alive),
               "path": path_search(project, text, wanted)}
    if lexicon is not None:
        signals["lexicon"] = {p: s for p, s in lexicon.score(text, alive, renamed, follow).items()
                              if kind(p) == wanted}
    if code is not None:
        signals["code"] = {p: v for p, v in code.score(text, wanted).items() if p in alive}
    if wanted == "test" and picked:
        signals["cochange"] = co_changed(project, list(picked)[:3], alive, renamed)
    pool = set()
    for scores in signals.values():
        pool.update(p for p, s in sorted(scores.items(), key=lambda x: (-x[1], x[0]))[:30]
                    if kind(p) == wanted and p in alive)
    found = project.memory.similar(text, 1)
    first = set()
    if found:
        source, tests = project.memory.docs[found[0][0]]
        first = set(source if wanted == "source" else tests)
    norm = {k: normed(v) for k, v in signals.items()}
    rank = {k: ranks(v) for k, v in signals.items()}
    rows = {}
    for p in pool:
        rows[p] = {"bias": 1., "memory": norm["memory"].get(p, 0.),
                   "memory_rank": rank["memory"].get(p, 0.), "path": norm["path"].get(p, 0.),
                   "path_rank": rank["path"].get(p, 0.),
                   "code": norm.get("code", {}).get(p, 0.), "code_rank": rank.get("code", {}).get(p, 0.),
                   "changes": log(1 + project.changed[p]) / 5,
                   "recency": 1 / (1 + (step - project.last[p]) / 200) if p in project.last else 0.,
                   "cochange": norm.get("cochange", {}).get(p, 0.),
                   "first_neighbour": float(p in first),
                   "lexicon": norm.get("lexicon", {}).get(p, 0.),
                   "lexicon_rank": rank.get("lexicon", {}).get(p, 0.)}
    return rows
