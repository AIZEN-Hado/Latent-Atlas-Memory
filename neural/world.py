"""An endless stream of short sentences, a few of which state facts that are asked about later.

A fact says: relation, thing A, thing B -> a two-word value. All facts are random, so none can
be learned into the weights; they have to be remembered. Every relation and thing has several
words, and a question uses different words from the fact. A fact may be stated again (repeated)
or corrected. The rest is boilerplate (fixed sentences) and chatter: new, surprising sentences
that use the words of facts and values but state nothing.
"""
import numpy as np

LENGTH = 12
RELATIONS, RELATION_WORDS = 32, 3
THINGS, THING_WORDS = 256, 3
VALUES, FILLER = 256, 100
NOW, BEFORE = 1, 2
FILL = 3
REL = FILL + FILLER
THING = REL + RELATIONS * RELATION_WORDS
VALUE = THING + THINGS * THING_WORDS
VOCAB = VALUE + VALUES
BOILER = np.random.default_rng(12345).integers(FILL, REL, (64, LENGTH))


def sentences(rng, parts):
    """Put the given columns of words, in order, at random places among filler."""
    n, m = parts.shape
    out = rng.integers(FILL, REL, (n, LENGTH))
    places = np.sort(rng.random((n, LENGTH)).argsort(1)[:, :m], 1)
    out[np.arange(n)[:, None], places] = parts
    return out


def words(rng, facts, form=None):
    """facts: [relation, a, b]. form: use this one word for each, instead of a random one."""
    n = len(facts)
    r, a, b = (np.full(n, form) if form is not None else rng.integers(0, k, n)
               for k in (RELATION_WORDS, THING_WORDS, THING_WORDS))
    return np.stack([REL + facts[:, 0] * RELATION_WORDS + r, THING + facts[:, 1] * THING_WORDS + a,
                     THING + facts[:, 2] * THING_WORDS + b], 1)


def stream(rng, n, questions, share=.3, change=.2, repeat=.2, hot=0., same_words=False,
           near=None):
    """n sentences and questions about them. hot: this share of changes goes to one in 100
    of the facts, so some facts are corrected many times. near: (relations, things) to draw all
    facts of this history from, so that a short history has the look-alikes of a long one."""
    kind = rng.choice(3, n, p=[share, (1 - share) / 2, (1 - share) / 2])     # fact, boiler, chatter
    kind[0] = 0
    text = np.empty((n, LENGTH), np.int32)
    text[kind == 1] = BOILER[rng.integers(0, 64, (kind == 1).sum())]
    c = int((kind == 2).sum())
    noise = np.concatenate([THING + rng.integers(0, THINGS * THING_WORDS, (c, 2)),
                            VALUE + rng.integers(0, VALUES, (c, 2))], 1)
    text[kind == 2] = sentences(rng, noise[np.arange(c)[:, None], rng.random((c, 4)).argsort(1)])
    where = np.flatnonzero(kind == 0)
    f = len(where)
    what = rng.choice(3, f, p=[1 - change - repeat, change, repeat])          # new, change, repeat
    what[0] = 0
    ids = np.where(what == 0, np.cumsum(what == 0) - 1, 0)
    old = np.flatnonzero(what)
    known = np.cumsum(what == 0)[old]
    ids[old] = (rng.random(len(old)) * known).astype(int)
    is_hot = (rng.random(len(old)) < hot) & (what[old] == 1)
    ids[old] = np.where(is_hot, (rng.random(len(old)) * np.maximum(1, known // 100)).astype(int), ids[old])
    count = ids.max() + 1
    keys = rng.choice(RELATIONS * THINGS * THINGS, count, replace=False) if count > 200_000 else \
        np.array(list(dict.fromkeys(rng.integers(0, RELATIONS * THINGS * THINGS, count * 2)))[:count])
    if near:
        nr, nt = near
        keys = rng.permutation(nr * nt * nt)
        twin = keys // nt ** 2 * nt ** 2 + keys % nt * nt + keys // nt % nt     # A-B becomes B-A
        both = np.stack([keys, np.where(rng.random(len(keys)) < .25, twin, keys)], 1).ravel()
        keys = both[np.sort(np.unique(both, return_index=True)[1])][:count]
        rel, thing = rng.permutation(RELATIONS)[:nr], rng.permutation(THINGS)[:nt]
        keys = (rel[keys // nt ** 2] * THINGS + thing[keys // nt % nt]) * THINGS + thing[keys % nt]
    facts = np.stack([keys // THINGS ** 2, keys // THINGS % THINGS, keys % THINGS], 1)
    said = rng.integers(0, VALUES, (f, 2))
    order = np.lexsort((np.arange(f), ids))                  # by fact, then by time
    first = np.r_[True, ids[order][1:] != ids[order][:-1]]
    fresh = what[order] != 2                                 # a repeat says what was said last
    last = np.maximum.accumulate(np.where(fresh | first, np.arange(f), 0))
    said[order] = said[order][last]
    text[where] = sentences(rng, np.concatenate([words(rng, facts[ids], 0 if same_words else None),
                                                 VALUE + said], 1))
    # history of each fact: its distinct versions in order
    versions = order[fresh | first]
    start = np.searchsorted(ids[versions], np.arange(count))
    many = np.diff(np.r_[start, len(versions)])
    ask = rng.integers(0, count, questions)
    changed = np.flatnonzero(many > 1)
    before = np.zeros(questions, bool)
    if len(changed):                                         # half: corrected facts, now or before
        half = rng.random(questions) < .5
        ask[half] = rng.choice(changed, half.sum())
        before = half & (rng.random(questions) < .5)
    pick = versions[start[ask] + many[ask] - 1 - before]
    q = np.concatenate([np.where(before, BEFORE, NOW)[:, None],
                        words(rng, facts[ask], 0 if same_words else None)], 1)
    full = sentences(rng, q)
    return dict(text=text, kind=kind, ask=full, answer=said[pick], before=before,
                many=many[ask], fact=ask, at=where[pick], ids_at=(where, ids))
