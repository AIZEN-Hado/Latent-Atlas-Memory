"""Score coding memories on a project's own history.

    python -m benchmarks.history.recall HISTORIES [--split dev|held_out]

At each sampled session the systems see only its description and what came before. Each
names five source files to edit and five test files to run. Scores: the share of the
session's real files found in those five, and the share of suggestions that no longer exist.
"""
import argparse
from collections import Counter, defaultdict
import json
from math import log
import random
import re
import sys

from benchmarks.history.episodes import kind, read, replay

DEV = ("django", "sympy", "pytest")
HELD_OUT = ("scikit-learn", "sphinx", "astropy", "xarray", "matplotlib", "requests", "pylint",
            "seaborn", "flask")
K, SAMPLE, WARMUP = 5, 400, .2
STOP = set("""a an the of to in on for and or is are be by with from as at it this that not
no fix fixed fixes refs ref add added adds use used make made when if into was were should
can now also only so do does don t s test tests""".split())
# Settings chosen on the development projects.
NEIGHBOURS, PATH_WEIGHT, PRIOR_WEIGHT, CO_WEIGHT = 20, .6, 0., .7


def words(text):
    text = re.sub(r"([a-z])([A-Z])", r"\1 \2", text)
    found = re.findall(r"#\d+|[A-Za-z][A-Za-z0-9]+", text)
    return [w.lower() for w in found if w.lower() not in STOP]


def path_words(path):
    return set(words(path.replace("/", " ").replace("_", " ").replace(".py", "")))


class Memory:
    """Past sessions: what each was about, and which files it changed."""
    def __init__(self):
        self.docs, self.index, self.lengths = [], defaultdict(list), []
        self.by_source = defaultdict(list)

    def add(self, text, source, tests):
        counts = Counter(words(text))
        i = len(self.docs)
        self.docs.append((source, tests))
        for path in source:
            self.by_source[path].append(i)
        self.lengths.append(sum(counts.values()))
        for w, n in counts.items():
            self.index[w].append((i, n))

    def similar(self, text, top=None):
        """BM25 over past descriptions."""
        top = top or NEIGHBOURS
        n = len(self.docs)
        if not n:
            return []
        mean = sum(self.lengths) / n
        score = defaultdict(float)
        for w in set(words(text)):
            posting = self.index.get(w)
            if not posting:
                continue
            idf = log(1 + (n - len(posting) + .5) / (len(posting) + .5))
            for i, tf in posting:
                score[i] += idf * tf * 2.2 / (tf + 1.2 * (.25 + .75 * self.lengths[i] / mean))
        return sorted(score.items(), key=lambda x: -x[1])[:top]


class Project:
    """Running state that every system may read: files present, moves, change counts."""
    def __init__(self):
        self.memory, self.changed, self.last = Memory(), Counter(), {}
        self.by_word, self.words_of = defaultdict(set), {}
        self.earlier, self.moves = defaultdict(set), 0

    def names(self, path):
        """This path and every older path that was moved to it."""
        out, todo = {path}, [path]
        while todo:
            for old in self.earlier.get(todo.pop(), ()):
                if old not in out:
                    out.add(old)
                    todo.append(old)
        return out

    def sync(self, alive, renamed):
        for old, new in list(renamed.items())[self.moves:]:
            self.earlier[new].add(old)
        self.moves = len(renamed)
        for path in alive - self.words_of.keys():
            if kind(path):
                self.words_of[path] = path_words(path)
                for w in self.words_of[path]:
                    self.by_word[w].add(path)
        for path in [p for p in self.words_of if p not in alive]:
            for w in self.words_of.pop(path):
                self.by_word[w].discard(path)

    def learn(self, commit, step):
        self.memory.add(f"{commit['subject']} {commit['body']}", commit["source"], commit["tests"])
        for path in commit["source"] + commit["tests"]:
            self.changed[path] += 1
            self.last[path] = step


def top(scores, kind_wanted, k=K):
    ranked = sorted(scores.items(), key=lambda x: (-x[1], x[0]))
    return [p for p, s in ranked if s > 0 and kind(p) == kind_wanted][:k]


def path_search(project, text, wanted):
    """No memory: match the description's words against file paths, weighted by rarity."""
    n = max(1, len(project.words_of))
    scores = defaultdict(float)
    for w in set(words(text)):
        holders = [p for p in project.by_word.get(w, ()) if kind(p) == wanted]
        for p in holders:
            scores[p] += log(n / len(holders))
    return scores


def follow(path, renamed, alive):
    seen = set()
    while path not in alive and path in renamed and path not in seen:
        seen.add(path)
        path = renamed[path]
    return path if path in alive else None


def votes(project, text, wanted, renamed=None, alive=None, moves=True):
    """Files changed by similar past sessions, weighted by similarity. With alive, deleted
    files are dropped, and with moves also moved files are followed to their new path."""
    scores = defaultdict(float)
    found = project.memory.similar(text)
    best = found[0][1] if found else 1
    for i, sim in found:
        source, tests = project.memory.docs[i]
        for p in (source if wanted == "source" else tests):
            if alive is not None:
                p = follow(p, renamed if moves else {}, alive)
                if p is None:
                    continue
            scores[p] += sim / best
    return scores


def co_changed(project, sources, alive, renamed):
    """Tests that past sessions changed together with these source files."""
    scores = defaultdict(float)
    for rank, path in enumerate(sources):
        for i in {i for old in project.names(path) for i in project.memory.by_source.get(old, ())}:
            source, tests = project.memory.docs[i]
            for t in tests:
                t = follow(t, renamed, alive)
                if t:
                    scores[t] += 1 / (len(source) * (rank + 1))
    return scores


def blend(*parts):
    out = defaultdict(float)
    for weight, scores in parts:
        if scores:
            peak = max(scores.values()) or 1
            for p, s in scores.items():
                out[p] += weight * s / peak
    return out


def atlas(project, text, alive, renamed, moves=True, paths=True, prior=True, co=True):
    known = {p: log(1 + project.changed[p]) for p in project.words_of}
    source = blend((1., votes(project, text, "source", renamed, alive, moves)),
                   (PATH_WEIGHT if paths else 0, path_search(project, text, "source")),
                   (PRIOR_WEIGHT if prior else 0,
                    {p: v for p, v in known.items() if kind(p) == "source"}))
    picked = top(source, "source")
    tests = blend((1., votes(project, text, "test", renamed, alive, moves)),
                  (CO_WEIGHT if co else 0, co_changed(project, picked[:3], alive,
                                                      renamed if moves else {})),
                  (PATH_WEIGHT if paths else 0, path_search(project, text, "test")),
                  (PRIOR_WEIGHT if prior else 0,
                   {p: v for p, v in known.items() if kind(p) == "test"}))
    return picked, top(tests, "test")


ABLATIONS = {"atlas": {}, "atlas_no_moves": {"moves": False}, "atlas_no_paths": {"paths": False},
             "atlas_no_cochange": {"co": False}}


def systems(project, commit, alive, renamed):
    text = f"{commit['subject']} {commit['body']}"
    out = {}
    for wanted in ("source", "test"):
        live = [p for p in project.words_of if kind(p) == wanted]
        out[f"path_search/{wanted}"] = top(path_search(project, text, wanted), wanted)
        out[f"recent/{wanted}"] = sorted((p for p in live if p in project.last),
                                         key=lambda p: -project.last[p])[:K]
        out[f"frequent/{wanted}"] = sorted(live, key=lambda p: (-project.changed[p], p))[:K]
        out[f"memory/{wanted}"] = top(votes(project, text, wanted), wanted)
        out[f"memory_existing/{wanted}"] = top(votes(project, text, wanted, {}, alive, False),
                                               wanted)
    for name, options in ABLATIONS.items():
        out[f"{name}/source"], out[f"{name}/test"] = atlas(project, text, alive, renamed, **options)
    return out


def run(clone, sample=SAMPLE, seed=0):
    """Replay once to find the sessions, sample them, then replay again to score."""
    commits = read(clone)
    first = int(WARMUP * len(commits))
    found = [step for step, (c, _, _) in enumerate(replay(commits)) if c["session"] and step >= first]
    rng = random.Random(f"{clone.rstrip('/').rsplit('/', 1)[-1]}:{seed}")
    chosen = set(rng.sample(found, min(sample, len(found))))
    project, results = Project(), []
    for step, (commit, alive, renamed) in enumerate(replay(commits)):
        if not commit["session"]:
            continue
        if step in chosen:
            project.sync(alive, renamed)
            guess = systems(project, commit, alive, renamed)
            results.append(dict(step=step, source=commit["source"], tests=commit["tests"],
                                guess=guess, stale={name: sum(p not in alive for p in g)
                                                    for name, g in guess.items()}))
        project.learn(commit, step)
    return results


def score(results):
    out = defaultdict(lambda: Counter())
    for r in results:
        for name, guess in r["guess"].items():
            gold = r["source"] if name.endswith("/source") else r["tests"]
            found = len(set(guess) & set(gold))
            out[name].update(n=1, recall=found / len(gold), hit=float(found > 0),
                             stale=r["stale"][name] / max(1, len(guess)))
    return {name: {k: round(v / c["n"], 4) for k, v in c.items() if k != "n"} | {"n": c["n"]}
            for name, c in sorted(out.items())}


def recall_of(r, name):
    gold = r["source"] if name.endswith("/source") else r["tests"]
    return len(set(r["guess"][name]) & set(gold)) / len(gold)


def boot(groups, stat, draws=5000, seed=0):
    """95% interval of stat over sessions, resampled within each project."""
    rng = random.Random(seed)
    values = sorted(stat([rng.choices(g, k=len(g)) for g in groups]) for _ in range(draws))
    return [round(stat(groups), 4), round(values[int(.025 * draws)], 4),
            round(values[int(.975 * draws)], 4)]


def verdict(found):
    groups = list(found.values())

    def gain(a, b):
        return lambda gs: sum(recall_of(r, a) - recall_of(r, b) for g in gs for r in g) / \
            sum(len(g) for g in gs)

    def ratio(a, b):
        return lambda gs: sum(recall_of(r, a) for g in gs for r in g) / max(
            1e-9, sum(recall_of(r, b) for g in gs for r in g))

    out = dict(
        source_vs_memory_existing=boot(groups, gain("atlas/source", "memory_existing/source")),
        source_ratio_vs_path_search=boot(groups, ratio("atlas/source", "path_search/source")),
        tests_vs_memory_existing=boot(groups, gain("atlas/test", "memory_existing/test")),
        source_vs_plain_memory=boot(groups, gain("atlas/source", "memory/source")),
    )
    out["gate"] = {
        "1 source files: Atlas beats memory that skips missing files":
            out["source_vs_memory_existing"][1] > 0,
        "2 source files: Atlas at least doubles file-name search":
            out["source_ratio_vs_path_search"][1] >= 2,
        "3 tests: Atlas beats memory that skips missing files":
            out["tests_vs_memory_existing"][1] > 0,
    }
    return out


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("histories")
    cli.add_argument("--split", choices=("dev", "held_out"), default="dev")
    args = cli.parse_args()
    found = {}
    for name in DEV if args.split == "dev" else HELD_OUT:
        found[name] = run(f"{args.histories}/{name}.git")
        print(name, "done", file=sys.stderr, flush=True)
    print(json.dumps(dict(verdict(found), projects={k: score(v) for k, v in found.items()}),
                     indent=1))
