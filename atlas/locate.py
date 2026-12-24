"""Where to look: suggest the files and tests a coding task will need, from past tasks.

    loc = Locator("memory.sqlite")
    hint = loc.suggest("description of the task", files_in_repo)   # before working
    loc.learn("description of the task", files_changed, files_in_repo)  # after it is done

Signals, combined by a small logistic model that takes one learning step per finished task:

* similar past tasks (BM25 over their descriptions) and the files they changed
* a learned vocabulary: for each word, the share of past tasks using it that changed each file
* words of the description that appear in file paths
* optional code search, passed in by the caller
* how often and how recently each file changed, and tests changed together with the top files

Files that no longer exist are never suggested; moved files are followed when told with
moved(). Standard library only. benchmarks/history measures it on real project history.
"""
from collections import Counter, defaultdict
import json
from math import exp, log
import re
import sqlite3

K = 5
NEIGHBOURS, PATH_WEIGHT, CO_WEIGHT = 20, .6, .7
TEST = re.compile(r"(^|/)(tests?|testing)(/|$)|(^|/)test_[^/]*\.py$|_tests?\.py$|(^|/)conftest\.py$")
SKIP = re.compile(r"(^|/)(docs?|doc_src|examples?|benchmarks?|asv_bench|release|changelog\.d|"
                  r"\.github|ci|tools|scripts|build_tools)(/|$)")
STOP = set("""a an the of to in on for and or is are be by with from as at it this that not
no fix fixed fixes refs ref add added adds use used make made when if into was were should
can now also only so do does don t s test tests""".split())
FEATURES = ("bias", "memory", "memory_rank", "path", "path_rank", "code", "code_rank",
            "changes", "recency", "cochange", "first_neighbour", "lexicon", "lexicon_rank")
# Starting weights: the average learned on django, sympy and pytest (benchmarks/history).
START = {"bias": -2.6333, "memory": 2.3236, "memory_rank": 1.0338, "path": 1.5286, "path_rank": 1.1883, "code": 4.4351, "code_rank": 0.8722, "changes": -3.4533, "recency": 0.2002, "cochange": 2.3014, "first_neighbour": 1.4307, "lexicon": 4.1875, "lexicon_rank": -0.6111}
SCHEMA = """
CREATE TABLE IF NOT EXISTS tasks(seq INTEGER PRIMARY KEY, clock INTEGER NOT NULL,
    description TEXT NOT NULL, source TEXT NOT NULL, tests TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS moves(seq INTEGER PRIMARY KEY, old TEXT NOT NULL, new TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS model(name TEXT PRIMARY KEY, value TEXT NOT NULL);
"""


# Other languages, as measured in benchmarks/history/polyglot.py.
OTHER = re.compile(r"\.(go|js|mjs|cjs|ts|tsx|jsx|rs|java|kt|rb|php|c|cc|cpp|h|hpp|cs|swift|scala)$")
OTHER_TEST = re.compile(
    r"(^|/)(tests?|testing|spec|specs|__tests__|test-?fixtures?)(/|$)|_test\.go$"
    r"|\.(test|spec)\.[cm]?[jt]sx?$|(Test|Tests)\.(java|kt)$|_spec\.rb$|(^|/)test_[^/]*\.rb$"
    r"|_test\.rb$|(^|/)src/test/")
OTHER_SKIP = re.compile(r"(^|/)(docs?|examples?|benchmarks?|bench|vendor|node_modules|dist|website|"
                        r"\.github|ci|tools|scripts|build|site)(/|$)|\.d\.ts$|\.min\.js$")


def kind(path):
    """"source", "test" or None for files that are neither."""
    if not path.endswith(".py"):
        if not OTHER.search(path):
            return None
        if OTHER_TEST.search(path):
            return "test"
        return None if OTHER_SKIP.search(path) else "source"
    if TEST.search(path):
        return "test"
    return None if SKIP.search(path) else "source"


def words(text):
    text = re.sub(r"([a-z])([A-Z])", r"\1 \2", text)
    found = re.findall(r"#\d+|[A-Za-z][A-Za-z0-9]+", text)
    return [w.lower() for w in found if w.lower() not in STOP]


def path_words(path):
    return set(words(path.replace("/", " ").replace("_", " ").replace(".py", "")))


def _normed(scores):
    peak = max(scores.values(), default=0) or 1
    return {p: s / peak for p, s in scores.items()}


def _ranks(scores):
    order = sorted(scores.items(), key=lambda x: (-x[1], x[0]))
    return {p: 1 / (1 + i) for i, (p, _) in enumerate(order)}


def _top(scores, wanted, k=K):
    ranked = sorted(scores.items(), key=lambda x: (-x[1], x[0]))
    return [p for p, s in ranked if s > 0 and kind(p) == wanted][:k]


class Locator:
    def __init__(self, path=":memory:", weights=None, rate=.05, l2=1e-4):
        self.db = sqlite3.connect(path)
        self.db.executescript(SCHEMA)
        self.rate, self.l2 = rate, l2
        self.docs, self.index, self.lengths, self.by_source = [], defaultdict(list), [], defaultdict(list)
        self.changed, self.last = Counter(), {}
        self.lex_n, self.with_word = 0, defaultdict(int)
        self.pairs = defaultdict(lambda: defaultdict(int))
        self.renamed, self.earlier = {}, defaultdict(set)
        self.by_word, self.words_of = defaultdict(set), {}
        self.clock = 0
        saved = self.db.execute("SELECT value FROM model WHERE name='weights'").fetchone()
        self.w = json.loads(saved[0]) if saved else dict(weights or START)
        for old, new in self.db.execute("SELECT old, new FROM moves ORDER BY seq"):
            self._move(old, new)
        for clock, text, source, tests in self.db.execute(
                "SELECT clock, description, source, tests FROM tasks ORDER BY seq"):
            self._remember(text, json.loads(source), json.loads(tests), clock)

    def close(self):
        self.db.close()

    # what is remembered

    def _remember(self, text, source, tests, clock):
        counts = Counter(words(text))
        i = len(self.docs)
        self.docs.append((source, tests))
        self.lengths.append(sum(counts.values()))
        for w, n in counts.items():
            self.index[w].append((i, n))
        for p in source:
            self.by_source[p].append(i)
        for p in source + tests:
            self.changed[p] += 1
            self.last[p] = clock
        self.lex_n += 1
        for w in set(words(text)):
            self.with_word[w] += 1
            for f in source + tests:
                self.pairs[w][f] += 1
        self.clock = max(self.clock, clock)

    def _move(self, old, new):
        self.renamed[old] = new
        self.earlier[new].add(old)

    def moved(self, old, new, save=True):
        """Tell the memory a file was moved, so what it knew about old applies to new.
        With save=False the caller commits the database itself, here and in learn()."""
        self.db.execute("INSERT INTO moves(old, new) VALUES(?, ?)", (old, new))
        if save:
            self.db.commit()
        self._move(old, new)

    def _follow(self, path, alive):
        seen = set()
        while path not in alive and path in self.renamed and path not in seen:
            seen.add(path)
            path = self.renamed[path]
        return path if path in alive else None

    def _names(self, path):
        out, todo = {path}, [path]
        while todo:
            for old in self.earlier.get(todo.pop(), ()):
                if old not in out:
                    out.add(old)
                    todo.append(old)
        return out

    def _sync(self, alive):
        for path in alive - self.words_of.keys():
            if kind(path):
                self.words_of[path] = path_words(path)
                for w in self.words_of[path]:
                    self.by_word[w].add(path)
        for path in [p for p in self.words_of if p not in alive]:
            for w in self.words_of.pop(path):
                self.by_word[w].discard(path)

    # signals

    def _similar(self, text, top=NEIGHBOURS):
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

    def _votes(self, text, wanted, alive):
        scores, found = defaultdict(float), self._similar(text)
        best = found[0][1] if found else 1
        for i, sim in found:
            source, tests = self.docs[i]
            for p in (source if wanted == "source" else tests):
                p = self._follow(p, alive)
                if p is not None:
                    scores[p] += sim / best
        return scores

    def _paths(self, text, wanted):
        n = max(1, len(self.words_of))
        scores = defaultdict(float)
        for w in set(words(text)):
            holders = [p for p in self.by_word.get(w, ()) if kind(p) == wanted]
            for p in holders:
                scores[p] += log(n / len(holders))
        return scores

    def _lexicon(self, text, alive):
        out = defaultdict(float)
        for w in set(words(text)):
            n = self.with_word.get(w, 0)
            if not n or n > .2 * self.lex_n:
                continue
            weight = log(self.lex_n / n)
            for f, c in self.pairs[w].items():
                f = self._follow(f, alive)
                if f:
                    out[f] += weight * c / (n + 2)
        return out

    def _cochanged(self, sources, alive):
        scores = defaultdict(float)
        for rank, path in enumerate(sources):
            for i in {i for old in self._names(path) for i in self.by_source.get(old, ())}:
                source, tests = self.docs[i]
                for t in tests:
                    t = self._follow(t, alive)
                    if t:
                        scores[t] += 1 / (len(source) * (rank + 1))
        return scores

    def _rows(self, text, wanted, alive, clock, code, picked):
        signals = {"memory": self._votes(text, wanted, alive), "path": self._paths(text, wanted),
                   "lexicon": {p: s for p, s in self._lexicon(text, alive).items()
                               if kind(p) == wanted}}
        if code is not None:
            signals["code"] = {p: v for p, v in code(text, wanted).items() if p in alive}
        if wanted == "test" and picked:
            signals["cochange"] = self._cochanged(list(picked)[:3], alive)
        pool = set()
        for scores in signals.values():
            pool.update(p for p, s in sorted(scores.items(), key=lambda x: (-x[1], x[0]))[:30]
                        if kind(p) == wanted and p in alive)
        found, first = self._similar(text, 1), set()
        if found:
            source, tests = self.docs[found[0][0]]
            first = set(source if wanted == "source" else tests)
        norm = {k: _normed(v) for k, v in signals.items()}
        rank = {k: _ranks(v) for k, v in signals.items()}
        rows = {}
        for p in pool:
            rows[p] = {"bias": 1., "memory": norm["memory"].get(p, 0.),
                       "memory_rank": rank["memory"].get(p, 0.), "path": norm["path"].get(p, 0.),
                       "path_rank": rank["path"].get(p, 0.),
                       "code": norm.get("code", {}).get(p, 0.),
                       "code_rank": rank.get("code", {}).get(p, 0.),
                       "changes": log(1 + self.changed[p]) / 5,
                       "recency": 1 / (1 + (clock - self.last[p]) / 200) if p in self.last else 0.,
                       "cochange": norm.get("cochange", {}).get(p, 0.),
                       "first_neighbour": float(p in first),
                       "lexicon": norm["lexicon"].get(p, 0.),
                       "lexicon_rank": rank["lexicon"].get(p, 0.)}
        return rows

    def _predict(self, x):
        z = sum(self.w.get(f, 0.) * v for f, v in x.items())
        return 1 / (1 + exp(-max(-30, min(30, z))))

    def _step(self, rows):
        pos = sum(1 for _, y in rows if y) or 1
        neg = len(rows) - pos or 1
        for x, y in rows:
            g = (self._predict(x) - y) * (.5 / pos if y else .5 / neg) * len(rows)
            for f, v in x.items():
                self.w[f] = self.w.get(f, 0.) - self.rate * (g * v + self.l2 * self.w.get(f, 0.))

    # public

    def suggest(self, description, files, code=None, clock=None, k=K):
        """{"source": [...], "test": [...], "why": {file: [(past task, similarity)]}}.

        files: every path in the repository now. code, optional: a function
        (text, "source" or "test") -> {path: score} from the caller's code search."""
        alive = files if isinstance(files, set) else set(files)
        self._sync(alive)
        clock = self.clock + 1 if clock is None else clock
        out, picked = {}, ()
        self._last_rows = {}
        for wanted in ("source", "test"):
            rows = self._rows(description, wanted, alive, clock, code, picked)
            self._last_rows[wanted] = rows
            out[wanted] = sorted(rows, key=lambda p: (-self._predict(rows[p]), p))[:k]
            if wanted == "source":
                picked = out[wanted]
        why = defaultdict(list)
        for i, sim in self._similar(description, 5):
            for p in self.docs[i][0] + self.docs[i][1]:
                p = self._follow(p, alive)
                if p in out["source"] or p in out["test"]:
                    why[p].append((i + 1, round(sim, 2)))
        out["why"] = dict(why)
        return out

    def learn(self, description, changed, files=None, code=None, clock=None, train=True,
              save=True):
        """Record a finished task and take one learning step on what it really changed.
        With train=False it is only remembered, as during a warm-up."""
        clock = self.clock + 1 if clock is None else clock
        changed = list(dict.fromkeys(changed))
        alive = set(files) if files is not None else set(self.words_of) | set(changed)
        source = [p for p in changed if kind(p) == "source"]
        tests = [p for p in changed if kind(p) == "test"]
        if train:
            self._sync(alive)
        picked = ()
        for wanted, gold in (("source", set(source)), ("test", set(tests))) if train else ():
            rows = self._rows(description, wanted, alive, clock, code, picked)
            ranked = sorted(rows, key=lambda p: (-self._predict(rows[p]), p))[:K]
            labelled = [(x, p in gold) for p, x in rows.items()]
            if any(y for _, y in labelled):
                self._step(labelled)
            if wanted == "source":
                picked = ranked
        self.db.execute("INSERT INTO tasks(clock, description, source, tests) VALUES(?,?,?,?)",
                        (clock, description, json.dumps(source), json.dumps(tests)))
        self.db.execute("INSERT OR REPLACE INTO model VALUES('weights', ?)", (json.dumps(self.w),))
        if save:
            self.db.commit()
        self._remember(description, source, tests, clock)
