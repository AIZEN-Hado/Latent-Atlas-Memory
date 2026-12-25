"""A small network with memory inside it.

It reads one sentence at a time and never sees two at once. Each sentence becomes a key, a value
and a worth, all vectors or numbers the network learned to make:

    write   store (k, v) if worth g = sigmoid(w.h) is above a half
    read    the K entries with the largest  b (q.k) + log g
    use     a second small network sees only the question and those K values, oldest first

The store grows with what was worth keeping. What the network thinks with stays K + 1 vectors.
"""
from functools import partial

import jax
import jax.numpy as jnp
import numpy as np

from neural.world import LENGTH, VALUE, VALUES, VOCAB

D, HEADS, KEY, K = 128, 4, 64, 16
LEFT = np.where(np.tri(LENGTH, dtype=bool), 0., -1e9).astype(np.float32)
FAST = 10.                               # words are rare, so their vectors must move faster


def dense(key, a, b, scale=1.):
    return dict(w=jax.random.normal(key, (a, b)) * scale / np.sqrt(a), b=jnp.zeros(b))


def lin(p, x):
    return x @ p["w"] + p["b"]


def norm(x):
    return (x - x.mean(-1, keepdims=True)) / (x.std(-1, keepdims=True) + 1e-5)


def block_init(key):
    ks = jax.random.split(key, 4)
    return dict(qkv=dense(ks[0], D, 3 * D), out=dense(ks[1], D, D, .5),
                up=dense(ks[2], D, 3 * D), down=dense(ks[3], 3 * D, D, .5))


def block(p, x, bias=0.):
    h = norm(x)
    q, k, v = (a.reshape(*a.shape[:-1], HEADS, D // HEADS).swapaxes(-2, -3)
               for a in jnp.split(lin(p["qkv"], h), 3, -1))
    att = jax.nn.softmax(q @ k.swapaxes(-1, -2) / np.sqrt(D // HEADS) + bias, -1)
    x = x + lin(p["out"], (att @ v).swapaxes(-2, -3).reshape(x.shape))
    return x + lin(p["down"], jax.nn.gelu(lin(p["up"], norm(x))))


def init(key):
    ks = jax.random.split(key, 16)
    return dict(tok=jax.random.normal(ks[0], (VOCAB, D)) * .05, pos=jax.random.normal(ks[1], (LENGTH, D)) * .5,
                enc=[block_init(ks[2]), block_init(ks[3])], pool=jax.random.normal(ks[4], (6, D)) * .1,
                key=dense(ks[5], 6 * D, KEY), val=dense(ks[7], 6 * D, D),
                want=dense(ks[8], 6 * D, D), worth=dense(ks[9], 6 * D, 1, .1), beta=jnp.array(3.2),
                rank=jax.random.normal(ks[10], (K + 1, D)) * .3, sim=dense(ks[11], 5, D),
                dec=[block_init(ks[12]), block_init(ks[13])], out=dense(ks[14], D, 2 * D), tell=dense(ks[15], D, 2 * D))


def unit(x):
    return x / (jnp.linalg.norm(x, axis=-1, keepdims=True) + 1e-6)


def encode(p, text):
    x = FAST * p["tok"][text] + p["pos"]
    # Left to right, as in a language model. Each word knows only those before it, so A-B and
    # B-A cannot add up to the same key. Without this they did, however much it practised.
    for b in p["enc"]:
        x = block(b, x, LEFT)
    x = norm(x)
    att = jax.nn.softmax(p["pool"] @ x.swapaxes(-1, -2) / np.sqrt(D) * 4, -1)
    return (att @ x).reshape(*x.shape[:-2], 6 * D)


def write(p, text):
    h = encode(p, text)
    return unit(lin(p["key"], h)), lin(p["val"], h), lin(p["worth"], h)[..., 0]


def ask(p, text):
    h = encode(p, text)
    return unit(lin(p["key"], h)), lin(p["want"], h)


def corrections(rel, values):
    """What newer evidence says about each memory. Entries are oldest first. m_i = exp(rel_i) is
    how well entry i fits the question, compared with the best one.

        newer_i = sum_{j after i} m_j                          0 for the newest that fits
        now     = sum_i m_i exp(-c newer_i) v_i                what holds now
        same_i  = cos(v_i, now)                                does it still say the same?
        older_i = sum_{j after i} m_j (1 - same_j)             0 for the last one that differs
    """
    m = jnp.exp(rel)
    after = lambda x: jnp.cumsum(x[:, ::-1], 1)[:, ::-1] - x
    newer = after(m)
    w = m * jnp.exp(-8 * newer)
    v = unit(norm(values))
    now = unit((w[..., None] * v).sum(1, keepdims=True))
    same = jnp.clip((v * now).sum(-1), 0, 1)
    older = after(m * (1 - same))
    return jnp.stack([rel, m, jnp.exp(-3 * newer), same, jnp.exp(-3 * older)], -1)


def use(p, want, values, scores, at):
    """want [Q,D], values [Q,K,D], scores [Q,K], at [Q,K]: when each was written."""
    order = jnp.argsort(at, 1)
    values = jnp.take_along_axis(values, order[..., None], 1)
    scores = jnp.take_along_axis(scores, order, 1)
    rel = scores - scores.max(1, keepdims=True)
    slots = norm(values) + p["rank"][1:values.shape[1] + 1] + lin(p["sim"], corrections(rel, values))
    x = jnp.concatenate([(norm(want) + p["rank"][0])[:, None], slots], 1)
    bias = jnp.concatenate([jnp.zeros((len(want), 1)), rel], 1)[:, None, None, :]
    for b in p["dec"]:
        x = block(b, x, bias)
    return name(p, lin(p["out"], norm(x[:, 0])))


def name(p, x):
    """Which value words does this vector stand for? Words are read and written in one space."""
    return x.reshape(-1, 2, D) @ p["tok"][VALUE:].T / np.sqrt(D) * 4 * FAST


def find(p, score, v, answer, w):
    """-log sum_i P(i | question) P(i was kept) P(answer | i): teaches every key at once which questions it
    can answer, from the answer alone. Nobody says which memory was the right one.
    Without P(kept) = g, only ratios of worth matter, and a price on storage makes the network
    shrink all of them together (seen in training: g fell to .02 with recall unchanged)."""
    told = jax.nn.log_softmax(name(p, lin(p["tell"], norm(v))))                  # [N, 2, words]
    explains = told[:, 0, answer[:, 0]].T + told[:, 1, answer[:, 1]].T            # [Q, N]
    return -jax.nn.logsumexp(jax.nn.log_softmax(score) + jax.lax.stop_gradient(explains)
                                + jax.nn.log_sigmoid(w), 1).mean()


def retell(p, text, v):
    """A memory should be able to retell its own sentence: its value words, in order. No labels."""
    have = text >= VALUE
    at = jnp.argsort(~have, 1, stable=True)[:, :2]
    said = jnp.take_along_axis(text, at, 1) - VALUE
    ok = have.sum(1) == 2
    each = -jnp.take_along_axis(jax.nn.log_softmax(name(p, lin(p["tell"], norm(v)))),
                                jnp.maximum(said, 0)[..., None], -1).sum((1, 2))
    return (each * ok).sum() / ok.sum()


def loss(p, text, question, answer, price, own):
    """own [Q, N]: 0 for sentences of the question's own history, very low for others."""
    k, v, w = write(p, text)
    q, want = ask(p, question)
    score = jnp.exp(p["beta"]) * q @ k.T + jax.nn.log_sigmoid(w) + own
    s, i = jax.lax.top_k(score, min(K, len(text)))
    logit = use(p, want, v[i], s, i)
    each = -jnp.take_along_axis(jax.nn.log_softmax(logit), answer[..., None], -1).sum((1, 2))
    right = (logit.argmax(-1) == answer).all(1).mean()
    return each.mean() + .5 * retell(p, text, v) + find(p, score, v, answer, w) + price * jax.nn.sigmoid(w).mean(), (each.mean(), right, jax.nn.sigmoid(w).mean())


write_fast = jax.jit(write)
ask_fast = jax.jit(ask)
use_fast = jax.jit(use)
