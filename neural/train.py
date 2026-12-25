"""Train on short histories only: python -m neural.train OUT [--steps N] [--seed S] [--longest N]"""
import argparse
from functools import partial
import pickle
import time

import jax
import jax.numpy as jnp
import numpy as np
import optax

from neural import model
from neural.world import stream


def main(out, steps, seed, longest, start=None, price=.05):
    p, rng = model.init(jax.random.PRNGKey(seed)), np.random.default_rng(seed)
    if start:
        p = jax.tree.map(jnp.asarray, pickle.load(open(start, "rb")))
    opt = optax.chain(optax.clip_by_global_norm(1.), optax.adamw(
        optax.warmup_cosine_decay_schedule(0, 1.5e-3, 300, steps, 5e-5), weight_decay=.01))
    state = opt.init(p)

    @partial(jax.jit)
    def step(p, state, text, question, answer, price, own):
        (_, seen), g = jax.value_and_grad(model.loss, has_aux=True)(p, text, question, answer, price, own)
        up, state = opt.update(g, state, p)
        return optax.apply_updates(p, up), state, seen

    began, logs = time.time(), []
    sizes, now, grown, charge = [n for n in (16, 512, 1024) if n <= longest], 0, 0, 0.
    now = len(sizes) - 1 if start else 0
    for i in range(steps):
        n = sizes[now]
        many = 32 if n == 16 else 1                                   # several short histories, kept apart
        # one history in two draws its facts from few things: A-B next to B-A, A-C and so on
        near = (int(rng.integers(2, 9)), int(rng.integers(16, 49))) if n > 16 and rng.random() < .5 else None
        d = [stream(rng, n, max(1, 512 // many), hot=.2, share=.7 if n == 512 else .3, near=near) for _ in range(many)]
        text, question, answer = (np.concatenate([x[k] for x in d]) for k in ("text", "ask", "answer"))
        own = np.where(np.repeat(np.arange(many), max(1, 512 // many))[:, None] == np.repeat(np.arange(many), n), 0, -1e4)
        # a longer history, and then a cost for keeping things, only once this one is recalled
        if i - grown >= 100 and (np.mean([x[1] for x in logs[-50:]]) > .8 or i - grown >= 2500):
            now, grown = min(now + 1, len(sizes) - 1), i
        if now == len(sizes) - 1 and np.mean([x[1] for x in logs[-50:]]) > .8:
            charge = min(price, charge + price / 300)
        p, state, seen = step(p, state, text, question, answer, charge, own.astype(np.float32))
        logs.append([float(x) for x in seen])
        if (i + 1) % 100 == 0:
            m = np.mean(logs[-100:], 0)
            print(f"{i + 1} n={n} loss {m[0]:.3f} right {m[1]:.3f} kept {m[2]:.3f} {time.time() - began:.0f}s", flush=True)
            pickle.dump(jax.tree.map(np.asarray, p), open(out, "wb"))


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("out")
    cli.add_argument("--steps", type=int, default=6000)
    cli.add_argument("--seed", type=int, default=0)
    cli.add_argument("--longest", type=int, default=1024)
    cli.add_argument("--start", help="go on from this network")
    a = cli.parse_args()
    main(a.out, a.steps, a.seed, a.longest, a.start)
