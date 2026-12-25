"""Tidy the store without a network, a label or a threshold set by hand.

Each new memory is compared with the most similar earlier one. Two causes can give that
similarity s: both are about the same thing, or they only look alike. Both are fitted to the
store itself (two bell curves, by expectation-maximisation), and a memory joins if

    log P(s | same) + log P(same)  >  log P(s | alike) + log P(alike)

This is the rule of Interizon's concept learning (docs/FROM_INTERIZON.md), for one number. Within
a group, a memory that says the same as the newest version refreshes it; one that says something
else is a new version. Only the two newest versions stay in the store that is searched. The rest
move to the archive: nothing is deleted, so a wrong merge can be undone.
"""
import numpy as np


def nearest_earlier(k, part=4096):
    """For each memory the most similar earlier one: (similarity, which)."""
    n = len(k)
    best, who = np.full(n, -1., np.float32), np.zeros(n, np.int64)
    for a in range(0, n, part):
        block = k[a:a + part]
        for b in range(0, a + 1, 8 * part):
            others = k[b:min(b + 8 * part, a + len(block))]
            s = block @ others.T
            if b + 8 * part > a:                            # the block meets itself: only the past
                rows = np.arange(a, a + len(block))[:, None]
                s[np.arange(b, b + len(others))[None] >= rows] = -1
            j = s.argmax(1)
            top = s[np.arange(len(block)), j]
            better = top > best[a:a + part]
            best[a:a + part][better], who[a:a + part][better] = top[better], j[better] + b
    return best, who


def two_causes(s, rounds=200):
    """Fit both bell curves; returns P(same | s)."""
    mean, spread, share = np.array([np.quantile(s, .3), s.max()]), np.array([s.std(), .01]), np.array([.5, .5])
    for _ in range(rounds):
        like = np.log(share) - np.log(spread) - .5 * ((s[:, None] - mean) / spread) ** 2
        p = np.exp(like - np.logaddexp(like[:, :1], like[:, 1:]))
        weight = p.sum(0) + 1e-9
        mean = (p * s[:, None]).sum(0) / weight
        spread = np.sqrt((p * (s[:, None] - mean) ** 2).sum(0) / weight) + 1e-4
        share = weight / weight.sum()
    p = p[:, 1]
    return np.where(s >= mean[1], 1., np.where(s <= mean[0], 0., p)), dict(mean=mean, spread=spread, share=share)


def merge(k, says):
    """k [N, KEY] and what each memory says [N, 2], oldest first. Returns which stay searchable."""
    s, who = nearest_earlier(k)
    same, fit = two_causes(s[1:])
    same = np.r_[False, same > .5]
    group, now, was = np.arange(len(k)), {}, {}
    for i in range(len(k)):
        g = group[i] = group[who[i]] if same[i] else i
        old = now.get(g)
        if old is not None and tuple(says[old]) != tuple(says[i]):
            was[g] = old
        now[g] = i
    return np.sort(np.array([*now.values(), *was.values()])), group, fit
