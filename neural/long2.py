"""python -m neural.long2 WEIGHTS [--sizes ...] [--seed S] [--often] [--no-search]

memory   the network with its store as it was written
merged   the same after neural/merge.py; only the newest two versions are searched
search+  word search with a perfect dictionary and a perfect reader. For a question that joins two
         facts, both must be among its best 16. It is only scored where an answer exists.
--often  a few facts are corrected very many times
"""
import argparse
import json
import pickle
import time

import jax
import numpy as np

from neural import model, model2
from neural.long import chunks, one_word, search, top
from neural.merge import merge
from neural.world import THING
from neural.world2 import stream

ask_fast, choose, follow, use, told, words_of = map(jax.jit, (
    model2.ask, model2.first_choice, model2.follow, model2.use, model2.told, model2.words_of))


def retold(p, v, part=8192):
    out, says = [], []
    for a in range(0, len(v), part):
        x = np.concatenate([v[a:a + part], np.zeros((part - len(v[a:a + part]), v.shape[1]), v.dtype)])
        t = told(p, x)
        says.append(np.asarray(t.argmax(-1))[:len(v) - a])
        out.append(np.asarray(words_of(p, t), np.float16)[:len(v) - a])
    return np.concatenate(out), np.concatenate(says)


def nearest(score, q, k, w, size, part=32):
    found = [top(score * q[a:a + part] @ k.T + w, size) for a in range(0, len(q), part)]
    return np.concatenate([f[0] for f in found])


def answer(p, d, k, v, w, said, at):
    """What the network says: words, and whether it knows. It is not told how many reads to do."""
    q, q1, want = map(np.asarray, ask_fast(p, d["ask"]))
    kept = -np.logaddexp(0, -w).astype(np.float32)
    beta, b1, null, null1 = (float(x) for x in (np.exp(p["beta"]), np.exp(p["beta1"]), p["null"], p["null1"]))
    two = np.asarray(model.lin(p["hop"], model.norm(want)))[:, 0] > 0
    i = nearest(b1, q1, k, kept, 32)
    sim = np.einsum("qd,qnd->qn", q1, k[i])
    c, _ = choose(p, sim, w[i], k[i], at[i])
    best = np.asarray(c).argmax(1)
    row = np.arange(len(q))
    q2 = np.asarray(follow(p, want, said[i[row, best]][:, None].astype(np.float32)))[:, 0]
    last = np.where(two[:, None], q2, q)
    j = nearest(beta, last, k, kept, model.K)
    s = beta * np.einsum("qd,qnd->qn", last, k[j]) + kept[j]
    beat = s.max(1) - beta * null
    beat = np.where(two, np.minimum(beat, 40 * (sim[row, best] - null1)), beat)
    logit, know = use(p, want, v[j], s, at[j], beat)
    return np.asarray(logit).argmax(-1), np.asarray(know) > 0, two


def marks(d, got, knows, two):
    right = np.where(d["known"], knows & (got == d["answer"]).all(1), ~knows)
    one, kn = ~d["joined"], d["known"]
    groups = dict(one=one & kn, now=one & kn & ~d["before"], before=one & kn & d["before"], joined=~one & kn,
                  unknown=~kn, unknown_one=one & ~kn, unknown_joined=~one & ~kn, often=one & kn & (d["many"] > 16))
    out = {n: [round(float(right[g].mean()), 4), int(g.sum())] for n, g in groups.items() if g.any()}
    out["said_unknown_wrongly"] = round(float((~knows)[one & kn].mean()), 4)
    out["reads_right"] = round(float((two == d["joined"]).mean()), 4)
    return out


def perfect_search(d):
    where, ids = d["ids_at"]
    fact = np.full(len(d["text"]), -1)
    fact[where] = ids
    newest = np.zeros(ids.max() + 1, int)
    newest[ids] = where                                     # the last write wins
    text, ask = one_word(d["text"]), one_word(d["ask"])
    hits = {}
    for name, need in (("joined", d["joined"] & d["known"]), ("one", ~d["joined"] & d["known"] & ~d["before"])):
        rows = np.flatnonzero(need)[:300]
        sub = dict(ids_at=d["ids_at"], fact=d["fact"][rows])
        ok = np.array([newest[f] in h for f, h in zip(d["fact"][rows], search(sub, text, ask[rows], model.K))])
        if name == "joined":
            sub["fact"] = d["first"][rows]
            ok &= np.array([newest[f] in h for f, h in zip(sub["fact"], search(sub, text, ask[rows], model.K))])
        hits[name] = round(float(ok.mean()), 4)
    return hits


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("model")
    cli.add_argument("--sizes", type=int, nargs="+", default=[1000, 10_000, 100_000, 1_000_000])
    cli.add_argument("--seed", type=int, default=100)
    cli.add_argument("--often", action="store_true")
    cli.add_argument("--no-search", action="store_true")
    cli.add_argument("--out")
    a = cli.parse_args()
    p, rows = pickle.load(open(a.model, "rb")), []
    for n in a.sizes:
        more = dict(change=.4, hot=.9) if a.often else {}
        d = stream(np.random.default_rng([a.seed, n]), n, 2000, 800, **more)
        r = dict(n=n)
        if not a.no_search:
            r["search+"] = perfect_search(d)
        ks, vs, ws, keep, fact = [], [], [], [], d["kind"] == 0
        for b in range(0, n, 2 ** 16):                      # only what is worth keeping is held
            k, v, w = chunks(model.write_fast, p, d["text"][b:b + 2 ** 16])
            keep.append(w > 0)
            for all_, x in ((ks, k), (vs, v), (ws, w)):
                all_.append(x[w > 0])
        k, v, w, keep = map(np.concatenate, (ks, vs, ws, keep))
        del ks, vs, ws
        r.update(facts=int(fact.sum()), facts_kept=float(keep[fact].mean()), other_kept=float(keep[~fact].mean()))
        at = np.flatnonzero(keep)
        said, says = retold(p, v)
        r["memory"] = marks(d, *answer(p, d, k, v, w, said, at))
        began = time.time()
        stay, group, fit = merge(k, says)
        r["merging"] = dict(seconds=round(time.time() - began, 1), searched=len(stay) / len(k),
                            groups=len(np.unique(group)), true_groups=int(d["ids_at"][1].max() + 1),
                            fit={x: np.round(y, 4).tolist() for x, y in fit.items()})
        r["merged"] = marks(d, *answer(p, d, k[stay], v[stay], w[stay], said[stay], at[stay]))
        rows.append(r)
        print(json.dumps(r, indent=None).replace(', "me', ',\n  "me').replace(', "se', ',\n  "se'), flush=True)
        if a.out:
            json.dump(rows, open(a.out, "w"), indent=1)


if __name__ == "__main__":
    main()
