"""python -m neural.train2 OUT --start WEIGHTS [--steps N] [--seed S]: histories of 1,024 sentences."""
import argparse
import pickle
import time

import jax
import jax.numpy as jnp
import numpy as np
import optax

from neural import model, model2
from neural.world2 import stream

N, QUESTIONS, JOINS = 1024, 400, 200


def main(out, start, steps, seed, price=.2):
    p, rng = jax.tree.map(jnp.asarray, pickle.load(open(start, "rb"))), np.random.default_rng([2, seed])
    p = {**model2.extend(p, jax.random.PRNGKey(seed)), **p}            # new parts only where missing
    opt = optax.chain(optax.clip_by_global_norm(1.), optax.adamw(
        optax.warmup_cosine_decay_schedule(0, 1e-3, 200, steps, 3e-5), weight_decay=.01))
    state = opt.init(p)

    def step(p, state, text, ask, answer, known, own):
        (_, seen), g = jax.value_and_grad(model2.loss, has_aux=True)(p, text, ask, answer, known, JOINS, price, own)
        up, state = opt.update(g, state, p)
        return optax.apply_updates(p, up), state, seen
    step = jax.jit(step)
    began, logs = time.time(), []
    for i in range(steps):
        many = 1 if i >= steps * .5 else 4 if i >= steps * .3 else 8    # small histories first
        d = []
        for _ in range(many):
            near = (int(rng.integers(2, 9)), int(rng.integers(16, 49))) if rng.random() < .5 else None
            d.append(stream(rng, N // many, QUESTIONS // many, JOINS // many, near=near, decoys=.8))
        j = JOINS // many                                   # joins of all histories come first
        both = lambda k: np.concatenate([x[k][:j] for x in d] + [x[k][j:] for x in d])
        whose = np.concatenate([np.repeat(np.arange(many), j), np.repeat(np.arange(many), QUESTIONS // many - j)])
        own = np.where(whose[:, None] == np.repeat(np.arange(many), N // many), 0, -1e4).astype(np.float32)
        p, state, seen = step(p, state, np.concatenate([x["text"] for x in d]), both("ask"),
                              both("answer"), both("known"), own)
        logs.append({k: float(x) for k, x in seen.items()})
        if (i + 1) % 100 == 0:
            print(i + 1, " ".join(f"{k} {np.mean([x[k] for x in logs[-100:]]):.3f}" for k in logs[-1]),
                  f"{time.time() - began:.0f}s", flush=True)
            pickle.dump(jax.tree.map(np.asarray, p), open(out, "wb"))


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("out")
    cli.add_argument("--start", required=True)
    cli.add_argument("--steps", type=int, default=4000)
    cli.add_argument("--seed", type=int, default=0)
    a = cli.parse_args()
    main(a.out, a.start, a.steps, a.seed)
