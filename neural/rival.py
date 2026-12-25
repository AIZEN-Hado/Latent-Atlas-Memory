"""A search agent that looks twice, on the joined questions of neural/long2.py.

It splits the question perfectly, searches for the first fact, reads its newest version perfectly
if it is among the best 16, takes the thing named there, and searches again for the second fact.
plain: words as they are. dictionary: all words for one thing are made equal first.
"""
import json
import sys

import numpy as np

from neural.long import one_word, search
from neural.world import REL, THING
from neural.world2 import stream

SEED, SIZES, ASKED = 500, (1000, 10_000, 100_000, 1_000_000), 300


def look(d, text, query, facts, newest):
    hits = search(dict(ids_at=d["ids_at"], fact=facts), text, query, 16)
    return np.array([newest[f] in h for f, h in zip(facts, hits)])


def main(out):
    rows = []
    for n in SIZES:
        d = stream(np.random.default_rng([SEED, n]), n, 2000, 800)
        where, ids = d["ids_at"]
        newest = np.zeros(ids.max() + 1, int)
        newest[ids] = where
        ask = np.flatnonzero(d["joined"] & d["known"])[:ASKED]
        first, second = d["first"][ask], d["fact"][ask]
        r = dict(n=n)
        for name, change in (("plain", lambda x: x), ("dictionary", one_word)):
            text = change(d["text"])
            q = np.array([[w for w in row if w >= REL] for row in d["ask"][ask]])        # r1 A B r2 C
            fact = text[newest[first]]
            named = np.array([[w for w in row if w >= THING][2] for row in fact])        # the link
            q = change(q)
            one = look(d, text, q[:, :3], first, newest)
            two = look(d, text, np.stack([q[:, 3], named, q[:, 4]], 1), second, newest)
            r[name] = dict(first=float(one.mean()), both=float((one & two).mean()))
        rows.append(r)
        print(r, flush=True)
        json.dump(rows, open(out, "w"), indent=1)


if __name__ == "__main__":
    main(sys.argv[1])
