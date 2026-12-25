"""The network of neural/model.py that can also follow one fact to another, and say "unknown".

    unknown   an empty memory with score b.t competes with all others: P(empty) = "never told"
    follow    from memory i the next question is q' = F(question, v_i), and the answer is
              P(a) = sum_i P(i | q) sum_j P(j | F(q, v_i)) P(a | j)
    choose    two reads if h = sigmoid(w.question) is above a half

It is taught by final answers and by how many reads a question takes. Nobody says which facts
were needed or in which order. Without the number of reads it settled on a shortcut: guess the
second fact from its own half of the question, which works in short histories only.
"""
import jax
import jax.numpy as jnp
import numpy as np

from neural.model import D, FAST, K, KEY, block, corrections, dense, encode, lin, norm, unit, write
from neural.world import THING
from neural.world2 import BEFORE, JOIN

FIRST = 32                               # how many first memories are followed while learning


def extend(p, key):
    ks = jax.random.split(key, 6)
    hop = dense(ks[0], D, 1, .1)
    return dict(p, start=jax.tree.map(jnp.array, p["key"]), beta1=jnp.array(1.6), null1=jnp.array(.5), null=jnp.array(.85), hop=hop, f0=dense(ks[5], 3 * D, KEY), f1=dense(ks[1], 3 * D, 2 * D), f2=dense(ks[2], 2 * D, KEY, .1),
                know=dense(ks[3], D, 1, .1), sure=dense(ks[4], 2, D, .1))


def name(p, x):
    return x.reshape(*x.shape[:-1], 2, D) @ p["tok"][THING:].T / np.sqrt(D) * 4 * FAST


def told(p, v):
    return jax.nn.log_softmax(name(p, lin(p["tell"], norm(v))))


def retell(p, text, t):
    """Its last two words that are not filler, from the memory alone. No labels."""
    have = text >= THING
    ok = have.sum(1) >= 2
    at = text.shape[1] - 1 - jnp.argsort(~have[:, ::-1], 1, stable=True)[:, :2][:, ::-1]
    said = jnp.maximum(jnp.take_along_axis(text, at, 1) - THING, 0)
    return -(jnp.take_along_axis(t, said[..., None], -1).sum((1, 2)) * ok).sum() / ok.sum()


def words_of(p, t):
    """What memories say, back in the space in which words are read."""
    return (jnp.exp(t) @ p["tok"][THING:] * FAST).reshape(*t.shape[:-2], 2 * D)


def follow(p, want, said):
    """The next question, from the first one and what a memory it found says."""
    x = jnp.concatenate([jnp.broadcast_to(norm(want)[:, None], (*said.shape[:-1], D)), said], -1)
    return unit(lin(p["f0"], x) + lin(p["f2"], jax.nn.gelu(lin(p["f1"], x))))


def by_time(at, *xs):
    order = jnp.argsort(at, 1)
    return [jnp.take_along_axis(x, order[..., None] if x.ndim == 3 else order, 1) for x in xs]


def ask(p, text):
    """The question for one read, the first question for two reads, and what is wanted."""
    h = encode(p, text)
    return unit(lin(p["key"], h)), unit(lin(p["start"], h)), lin(p["want"], h)


def first_choice(p, sim, w, keys, at):
    """log P of each found memory being the first step, and of none. Of memories about the same
    thing only the newest counts, and that is seen by comparing the memories with each other:
        newer_i = sum_{j later than i} exp(b (k_i.k_j - 1))
    The first question starts out vague (beta1 is small) and sharpens as it learns."""
    alike = jnp.exp(jnp.exp(p["beta"]) * (keys @ keys.swapaxes(1, 2) - 1) + jax.nn.log_sigmoid(w)[:, None])
    newer = (alike * (at[:, None, :] > at[:, :, None])).sum(-1)
    b1 = jnp.exp(p["beta1"])
    c = jnp.concatenate([b1 * sim + jax.nn.log_sigmoid(w) - 8 * newer, jnp.full((len(sim), 1), b1 * p["null1"])], 1)
    c = jax.nn.log_softmax(c)
    return c[:, :-1], c[:, -1]


def use(p, want, values, scores, at, margin):
    """As before, but it also hears how far the best memory beat the empty one."""
    scores, values = by_time(at, scores, values)
    rel = scores - scores.max(1, keepdims=True)
    slots = norm(values) + p["rank"][1:values.shape[1] + 1] + lin(p["sim"], corrections(rel, values))
    sure = lin(p["sure"], jnp.stack([jnp.tanh(margin), jnp.tanh(margin / 5)], -1))
    x = jnp.concatenate([(norm(want) + p["rank"][0] + sure)[:, None], slots], 1)
    bias = jnp.concatenate([jnp.zeros((len(want), 1)), rel], 1)[:, None, None, :]
    for b in p["dec"]:
        x = block(b, x, bias)
    x = norm(x[:, 0])
    return name(p, lin(p["out"], x)), lin(p["know"], x)[:, 0]


def loss(p, text, question, answer, known, joins, price, own):
    """The first `joins` questions take two reads, the others one. own [Q, N]: very low for
    sentences of another history."""
    lse, lsm, n = jax.nn.logsumexp, jax.nn.log_softmax, len(text)
    k, v, w = write(p, text)
    q, q1, want = ask(p, question)
    q, q1 = q[joins:], q1[:joins]
    beta, kept = jnp.exp(p["beta"]), jax.nn.log_sigmoid(w)
    empty = beta * p["null"]
    t = told(p, v)
    explains = jax.lax.stop_gradient(t[:, 0, answer[:, 0]].T + t[:, 1, answer[:, 1]].T)
    score = beta * q @ k.T + kept + own[joins:]
    one = lsm(jnp.concatenate([score, jnp.full((len(q), 1), empty)], 1))
    p_one = jnp.where(known[joins:], lse(one[:, :n] + explains[joins:] + kept, 1), one[:, n])

    sim = q1 @ k.T
    _, i = jax.lax.top_k(sim * jnp.exp(p["beta1"]) + kept + own[:joins], FIRST)
    mine = jnp.take_along_axis(own[:joins], i, 1)
    c, none = first_choice(p, jnp.take_along_axis(sim, i, 1) + mine, w[i], k[i], i)
    best = c.argmax(1)[:, None]
    margin = 40 * (jnp.take_along_axis(jnp.take_along_axis(sim, i, 1), best, 1)[:, 0] - p["null1"])
    q2 = follow(p, want[:joins], words_of(p, t)[i])
    s2 = beta * q2 @ k.T + kept + own[:joins, None]
    two = lsm(jnp.concatenate([s2, jnp.full((*s2.shape[:2], 1), empty)], -1))
    p_two = jnp.where(known[:joins], lse(c + lse(two[..., :n] + explains[:joins, None] + kept, -1), 1),
                      jnp.logaddexp(none, lse(c + two[..., n], 1)))
    h = lin(p["hop"], norm(want))[:, 0]
    reads = -jnp.concatenate([jax.nn.log_sigmoid(h[:joins]), jax.nn.log_sigmoid(-h[joins:])]).mean()
    # "before" without an answer: the fact itself may well be there, so finding it is no mistake
    skip = ~known & (question == BEFORE).any(1)
    find = -(jnp.concatenate([p_two, p_one]) * ~skip).mean() + reads

    s_last = jnp.concatenate([jnp.take_along_axis(s2, best[..., None], 1)[:, 0], score])
    s, i = jax.lax.top_k(s_last, K)
    beat = s[:, 0] - empty
    beat = jnp.concatenate([jnp.minimum(beat[:joins], margin), beat[joins:]])
    logit, know = use(p, want, v[i], s, i, beat)
    each = -jnp.take_along_axis(lsm(logit), answer[..., None], -1).sum((1, 2)) * known
    knows = jnp.where(known, -jax.nn.log_sigmoid(know), -jax.nn.log_sigmoid(-know))
    ok = jnp.where(known, (know > 0) & (logit.argmax(-1) == answer).all(1), know <= 0)
    g = jax.nn.sigmoid(w).mean()
    seen = dict(loss=(each + knows).mean(), joined=ok[:joins].mean(), single=ok[joins:].mean(),
                unknown=(ok * ~known).sum() / (~known).sum(), reads=reads,
                path=(jnp.exp(p_two) * known[:joins]).sum() / known[:joins].sum(),
                kept=g, null=p["null"], b1=jnp.exp(p["beta1"]), null1=p["null1"])
    return each.mean() + knows.mean() + find + .5 * retell(p, text, t) + price * g, seen
