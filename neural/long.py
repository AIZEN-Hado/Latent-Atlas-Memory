"""Histories far longer than in training: python -m neural.long MODEL [--sizes ...] [--seed S]

Every method answers the same questions from the same history.
    memory      the network: fixed working size, its own store
    all         the same network storing every sentence
    fixed       the network's keys and values in one matrix of fixed size (least squares, so the
                best such a matrix can do), as in memories that do not grow
    window      the network with only the latest K sentences
    search      plain word search (BM25) over the raw text, keeping the best K sentences; then a
                perfect reader who knows which of those state the fact and which is newest
    search+     the same after a perfect dictionary has made all words for one thing equal
"""
import argparse
import json
import pickle
import time

import numpy as np

from neural import model
from neural.world import FILL, LENGTH, REL, RELATION_WORDS, THING, THING_WORDS, VALUE, stream

CHUNK = 8192


def chunks(f, p, x):
    """Run f on x in parts of one size, straight into arrays of the final size."""
    done = None
    for a in range(0, len(x), CHUNK):
        part = x[a:a + CHUNK]
        got = f(p, np.concatenate([part, np.zeros((CHUNK - len(part), LENGTH), x.dtype)]))
        if done is None:
            done = [np.empty((len(x), *g.shape[1:]), np.float32) for g in got]
        for d, g in zip(done, got):
            d[a:a + len(part)] = np.asarray(g)[:len(part)]
    return done


def top(score, k):
    k = min(k, score.shape[1])
    i = np.argpartition(-score, k - 1, 1)[:, :k].copy()       # a view would keep all of it alive
    return i, np.take_along_axis(score, i, 1)


def nearest(p, q, k, w, size, part=32):
    beta = float(np.exp(p["beta"]))
    log_w = -np.logaddexp(0, -w).astype(np.float32)
    found = [top(beta * q[a:a + part] @ k.T + log_w, size) for a in range(0, len(q), part)]
    return np.concatenate([f[0] for f in found]), np.concatenate([f[1] for f in found])


def answer(p, want, v, i, s, at):
    if i.shape[1] < model.K:                                  # a store smaller than K
        more = model.K - i.shape[1]
        i = np.pad(i, ((0, 0), (0, more)), mode="edge")
        s = np.pad(s, ((0, 0), (0, more)), constant_values=-1e4)
    return np.asarray(model.use_fast(p, want, v[i], s, at[i])).argmax(-1)


def one_word(text):
    """A perfect dictionary: every word for a thing becomes the same word."""
    t = text.copy()
    r, a = (t >= REL) & (t < THING), (t >= THING) & (t < VALUE)
    t[r] = REL + (t[r] - REL) // RELATION_WORDS * RELATION_WORDS
    t[a] = THING + (t[a] - THING) // THING_WORDS * THING_WORDS
    return t


def search(d, text, question, size):
    """BM25; all sentences have one length, so it is a sum of word weights."""
    from collections import defaultdict
    index = defaultdict(list)
    wanted = set(question[question >= FILL].tolist())
    asked = np.zeros(VALUE + 10_000, bool)
    asked[list(wanted)] = True
    rows, cols = np.nonzero(asked[text])
    for r, w in zip(rows.tolist(), text[rows, cols].tolist()):
        if not index[w] or index[w][-1] != r:
            index[w].append(r)
    n, hits = len(text), []
    where, ids = d["ids_at"]
    fact_of = np.full(n, -1)
    fact_of[where] = ids
    for q, f in zip(question, d["fact"]):
        score = np.zeros(n, np.float32)
        for w in set(q[q >= FILL].tolist()):
            got = index[w]
            score[got] += np.log(1 + (n - len(got) + .5) / (len(got) + .5))
        best = np.lexsort((-np.arange(n), -score))[:size] if n < 20_000 else None
        if best is None:                                      # the same, without sorting everything
            cut = np.partition(score, n - size)[n - size]
            may = np.flatnonzero(score >= max(cut, 1e-9))
            best = may[np.lexsort((-may, -score[may]))][:size]
        right = np.sort(best[fact_of[best] == f])
        hits.append(right)
    return hits


def said(text):
    have = text >= VALUE
    at = np.argsort(~have, 1, kind="stable")[:, :2]
    return np.take_along_axis(text, at, 1) - VALUE


def read_perfectly(d, hits):
    good = []
    for q, h in enumerate(hits):
        seen = []
        for v in map(tuple, said(d["text"][h]).tolist() if len(h) else []):
            if not seen or seen[-1] != v:
                seen.append(v)
        back = 1 + int(d["before"][q])
        good.append(len(seen) >= back and seen[-back] == tuple(d["answer"][q].tolist()))
    return np.array(good)


def test(p, d, slow=True):
    right = {}
    if slow:
        right["search"] = read_perfectly(d, search(d, d["text"], d["ask"], model.K))
        right["search+"] = read_perfectly(d, search(d, one_word(d["text"]), one_word(d["ask"]), model.K))
    began = time.time()
    k, v, w = chunks(model.write_fast, p, d["text"])
    writing = time.time() - began
    q, want = map(np.asarray, model.ask_fast(p, d["ask"]))
    ok = lambda got: (got == d["answer"]).all(1)
    keep = np.flatnonzero(w > 0)
    began = time.time()
    right["memory"] = ok(answer(p, want, v[keep], *nearest(p, q, k[keep], w[keep], model.K), keep))
    asking = (time.time() - began) / len(q)
    if len(k) <= 200_000:                                     # too much memory here beyond that
        right["all"] = ok(answer(p, want, v, *nearest(p, q, k, w, model.K), np.arange(len(k))))
    a = max(0, len(k) - model.K)
    right["window"] = ok(answer(p, want, v[a:], *nearest(p, q, k[a:], w[a:], model.K), np.arange(a, len(k))))
    x, y = k[keep], v[keep]
    m = np.linalg.solve((x.T @ x).astype(np.float64) + 1e-2 * np.eye(x.shape[1]), x.T @ y).astype(np.float32)
    recalled = np.repeat((q @ m)[:, None], model.K, 1)
    right["fixed"] = ok(np.asarray(model.use_fast(p, want, recalled, np.tile([0.] + [-1e4] * (model.K - 1), (len(q), 1)).astype(np.float32),
                                                  np.tile(np.arange(model.K), (len(q), 1)))).argmax(-1))
    kinds = dict(now=~d["before"] & (d["many"] == 1), corrected=~d["before"] & (d["many"] > 1),
                 before=d["before"], many=d["many"] > model.K)
    out = {m: dict(all=float(r.mean()), **{n: float(r[s].mean()) if s.any() else None for n, s in kinds.items()})
           for m, r in right.items()}
    fact = d["kind"] == 0
    return dict(right=out, stored=len(keep) / len(k), facts_kept=float((w > 0)[fact].mean()),
                other_kept=float((w > 0)[~fact].mean()), facts=int(fact.sum()),
                seconds_to_write=writing, seconds_per_question=asking, most_changes=int(d["many"].max()))


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("model")
    cli.add_argument("--sizes", type=int, nargs="+", default=[1000, 10_000, 100_000, 1_000_000])
    cli.add_argument("--seed", type=int, default=100)
    cli.add_argument("--questions", type=int, default=1000)
    cli.add_argument("--same-words", action="store_true")
    cli.add_argument("--hot", type=float, default=.2)
    cli.add_argument("--no-search", action="store_true", help="search does not depend on the network")
    cli.add_argument("--out")
    a = cli.parse_args()
    p, rows = pickle.load(open(a.model, "rb")), []
    for n in a.sizes:
        d = stream(np.random.default_rng([a.seed, n]), n, a.questions, hot=a.hot, same_words=a.same_words)
        r = dict(n=n, **test(p, d, not a.no_search))
        rows.append(r)
        print(f"--- {n:,} sentences, {r['facts']:,} facts; stored {r['stored']:.3f} (facts {r['facts_kept']:.3f}, "
              f"other {r['other_kept']:.4f}); write {r['seconds_to_write']:.0f}s, ask {1000 * r['seconds_per_question']:.1f}ms")
        for m, x in r["right"].items():
            print(f"  {m:8}", {k: None if y is None else round(y, 3) for k, y in x.items()}, flush=True)
    if a.out:
        json.dump(rows, open(a.out, "w"), indent=1)


if __name__ == "__main__":
    main()
