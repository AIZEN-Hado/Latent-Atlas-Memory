"""The stream of neural/world.py with three more things a memory must handle.

Some facts point at others: the first word of the value names the thing another fact is about. A
JOIN question gives relation, A, B of the first and only the relation and second thing of the
other, so both must be found, one after the other. And some questions have no answer: the fact
was never stated (often only a look-alike was), or it was never different before.
"""
import numpy as np

from neural.world import (BEFORE, BOILER, FILL, LENGTH, NOW, REL, RELATION_WORDS, RELATIONS, THING,
                          THING_WORDS, THINGS, VALUE, VALUES, VOCAB, words)

JOIN = FILL                              # takes the first filler word
BOILER = np.where(BOILER == JOIN, JOIN + 1, BOILER)
SAID = VOCAB - THING                     # a value word can be any thing or value word


def sentences(rng, parts):
    n, m = parts.shape
    out = rng.integers(FILL + 1, REL, (n, LENGTH))
    places = np.sort(rng.random((n, LENGTH)).argsort(1)[:, :m], 1)
    out[np.arange(n)[:, None], places] = parts
    return out


def code(f):
    return (f[..., 0] * THINGS + f[..., 1]) * THINGS + f[..., 2]


def pick_keys(rng, count, near):
    if near:
        nr, nt = near
        keys = rng.permutation(nr * nt * nt)
        twin = keys // nt ** 2 * nt ** 2 + keys % nt * nt + keys // nt % nt     # A-B becomes B-A
        both = np.stack([keys, np.where(rng.random(len(keys)) < .25, twin, keys)], 1).ravel()
        keys = both[np.sort(np.unique(both, return_index=True)[1])][:count]
        rel, thing = rng.permutation(RELATIONS)[:nr], rng.permutation(THINGS)[:nt]
        return np.stack([rel[keys // nt ** 2], thing[keys // nt % nt], thing[keys % nt]], 1)
    keys = rng.choice(RELATIONS * THINGS * THINGS, count, replace=False)
    return np.stack([keys // THINGS ** 2, keys // THINGS % THINGS, keys % THINGS], 1)


def add_decoys(rng, facts, share):
    out, seen = [], set()
    things = np.unique(facts[:, 1:])
    for f in facts.tolist():
        if out and rng.random() < share:
            for _ in range(8):
                g = list(out[rng.integers(len(out))])
                part = rng.choice(3, p=[.15, .7, .15])
                g[part] = int(rng.integers(RELATIONS) if part == 0 else rng.choice(things))
                if tuple(g) not in seen:
                    f = g
                    break
        if tuple(f) in seen:                                # rare: a decoy took this place
            f = next(g for g in iter(lambda: [int(rng.integers(RELATIONS)), *map(int, rng.integers(0, THINGS, 2))], None)
                     if tuple(g) not in seen)
        seen.add(tuple(f))
        out.append(f)
    return np.array(out)


def absent(rng, facts, stated, things):
    """Look-alikes of these facts that were never stated; None-stated flag tells which worked."""
    n, g = len(facts), facts.copy()
    how = rng.integers(0, 4, n)
    g[how == 0] = g[how == 0][:, [0, 2, 1]]
    for part, pool in ((0, np.unique(facts[:, 0])), (1, things), (2, things)):
        at = how == part + 1
        g[at, part] = rng.choice(pool, at.sum())
    return g, ~np.isin(code(g), stated)


def stream(rng, n, questions, joins=0, share=.3, change=.2, repeat=.2, hot=.2, link=.3,
           unknown=.2, near=None, decoys=0.):
    """The first `joins` questions need two facts. decoys: this share of facts differ from an
    earlier one in a single part, mostly the one that a join has to fetch from its first fact.
    Long histories are full of these by chance; short ones must be given them."""
    kind = rng.choice(3, n, p=[share, (1 - share) / 2, (1 - share) / 2])
    kind[:2] = 0
    text = np.empty((n, LENGTH), np.int32)
    text[kind == 1] = BOILER[rng.integers(0, 64, (kind == 1).sum())]
    c = int((kind == 2).sum())
    noise = np.concatenate([THING + rng.integers(0, THINGS * THING_WORDS, (c, 2)),
                            VALUE + rng.integers(0, VALUES, (c, 2))], 1)
    text[kind == 2] = sentences(rng, noise[np.arange(c)[:, None], rng.random((c, 4)).argsort(1)])
    where = np.flatnonzero(kind == 0)
    f = len(where)
    what = rng.choice(3, f, p=[1 - change - repeat, change, repeat])          # new, change, repeat
    what[:2] = 0
    ids = np.where(what == 0, np.cumsum(what == 0) - 1, 0)
    old = np.flatnonzero(what)
    known_by = np.cumsum(what == 0)[old]
    ids[old] = (rng.random(len(old)) * known_by).astype(int)
    is_hot = (rng.random(len(old)) < hot) & (what[old] == 1)
    ids[old] = np.where(is_hot, (rng.random(len(old)) * np.maximum(1, known_by // 100)).astype(int), ids[old])
    count = ids.max() + 1
    facts = pick_keys(rng, count, near)
    if decoys:
        facts = add_decoys(rng, facts, decoys)
    # what each statement says; a link names (with any of its words) the first thing of another fact
    links = rng.random(count) < link
    links[0] |= joins > 0
    target = rng.integers(0, count - 1, f)
    target += target >= ids
    said = VALUE + rng.integers(0, VALUES, (f, 2))
    said[:, 0] = np.where(links[ids], THING + facts[target, 1] * THING_WORDS + rng.integers(0, THING_WORDS, f), said[:, 0])
    order = np.lexsort((np.arange(f), ids))
    first = np.r_[True, ids[order][1:] != ids[order][:-1]]
    fresh = what[order] != 2
    last = np.maximum.accumulate(np.where(fresh | first, np.arange(f), 0))
    said[order], target[order] = said[order][last], target[order][last]
    text[where] = sentences(rng, np.concatenate([words(rng, facts[ids]), said], 1))
    versions = order[fresh | first]
    start = np.searchsorted(ids[versions], np.arange(count))
    many = np.diff(np.r_[start, len(versions)])
    newest = versions[start + many - 1]
    stated, things = np.sort(code(facts)), np.unique(facts[:, 1:])

    # questions about one fact
    m = questions - joins
    ask = rng.integers(0, count, m)
    changed = np.flatnonzero(many > 1)
    before = np.zeros(m, bool)
    if len(changed):
        half = rng.random(m) < .5
        ask[half] = rng.choice(changed, half.sum())
        before = half & (rng.random(m) < .5)
    pick = versions[start[ask] + many[ask] - 1 - before]
    asked, known, u = facts[ask], np.ones(m, bool), rng.random(m)
    other, none = absent(rng, asked, stated, things)
    gone = (u < unknown * .7) & none
    asked = np.where(gone[:, None], other, asked)
    same = np.flatnonzero(many == 1)                         # "before" of what never changed
    never = (u > 1 - unknown * .3) & (len(same) > 0)
    if never.any():
        ask[never] = rng.choice(same, never.sum())
        asked[never], before[never] = facts[ask[never]], True
    known = ~(gone | never)
    single = np.concatenate([np.where(before, BEFORE, NOW)[:, None], words(rng, asked)], 1)

    # questions that join two
    from_ = np.flatnonzero(links)
    if joins and not len(from_):
        raise ValueError("no links in this history")
    i = rng.choice(from_, joins) if joins else np.zeros(0, int)
    j = target[newest[i]]
    one, two = facts[i], facts[j]
    u = rng.random(joins)
    o1, n1 = absent(rng, one, stated, things)
    o2 = two.copy()
    part = np.where(rng.random(joins) < .5, 0, 2)
    o2[np.arange(joins), part] = np.where(part == 0, rng.choice(np.unique(facts[:, 0]), joins), rng.choice(things, joins))
    n2 = ~np.isin(code(o2), stated)
    lost1, lost2 = (u < unknown * .4) & n1, (u > 1 - unknown * .6) & n2
    one, two = np.where(lost1[:, None], o1, one), np.where(lost2[:, None], o2, two)
    w2 = words(rng, two)
    double = np.concatenate([np.full((joins, 1), JOIN), words(rng, one), w2[:, [0, 2]]], 1)

    known = np.concatenate([~(lost1 | lost2), known])
    answer = np.concatenate([said[newest[j]], said[pick]]) - THING
    return dict(text=text, kind=kind, known=known, answer=np.where(known[:, None], answer, 0),
                ask=np.concatenate([sentences(rng, double), sentences(rng, single)]).astype(np.int32),
                joined=np.arange(questions) < joins, before=np.r_[np.zeros(joins, bool), before],
                never=np.r_[np.zeros(joins, bool), never],
                many=np.concatenate([np.maximum(many[i], many[j]), many[ask]]), fact=np.concatenate([j, ask]),
                first=np.concatenate([i, np.full(m, -1)]), ids_at=(where, ids), said=said, what=what)
