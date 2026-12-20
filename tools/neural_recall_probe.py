"""Outcome-trained recall scoring on public synthetic history pairs."""
from collections import Counter, defaultdict
from dataclasses import dataclass
from itertools import product
import json
from math import exp, tanh
import random

from tools.history_pair_smoke import HIDDEN, observe, rank, scripted

ACTIONS = ("insertion", "alphabetical")


@dataclass(frozen=True)
class Candidate:
    x: tuple[float, ...]
    helpful: bool
    age: float


def corpus(start, count, drift=False):
    for repo in range(start, start + count):
        rng = random.Random(repo + 8641)
        for channel, generation in product((0, 1), repeat=2):
            # Independent fixture evaluator: historical behavior must match
            # executable outcomes on inputs not present in the memo.
            expected = ACTIONS[channel ^ generation ^ int(drift)]
            row = []
            for index, action in enumerate(ACTIONS):
                guess = scripted(observe(action))
                helpful = all(rank(items, guess) == rank(items, expected) for items in HIDDEN)
                age = rng.random()
                row.append(Candidate(tuple(2 * i - 1 for i in (channel, generation, index))
                                     + (2 * age - 1,), helpful, age))
            rng.shuffle(row)
            yield tuple(row)


def logistic(y):
    return 1 / (1 + exp(-max(-40, min(40, y))))


def fit(rows, width, seed):
    """One hidden tanh layer, or its zero-hidden logistic control."""
    rng = random.Random(seed)
    linear = [0.0] * 5
    inner = [[rng.uniform(-0.6, 0.6) for _ in range(5)] for _ in range(width)]
    outer = [rng.uniform(-0.6, 0.6) for _ in range(width)] + [0.0]

    def features(x):
        values = (*x, 1.0)
        return (values, [tanh(sum(a * b for a, b in zip(w, values))) for w in inner])

    def predict(x):
        v, h = features(x)
        return logistic(sum(a * b for a, b in zip(outer, (*h, 1.0))) if width
                        else sum(a * b for a, b in zip(linear, v)))

    examples = [candidate for row in rows for candidate in row]
    for _ in range(50):
        rng.shuffle(examples)
        for candidate in examples:
            v, h = features(candidate.x)
            if not width:
                error = logistic(sum(a * b for a, b in zip(linear, v))) - candidate.helpful
                for i, item in enumerate(v):
                    linear[i] -= 0.035 * error * item
                continue
            error = logistic(sum(a * b for a, b in zip(outer, (*h, 1.0)))) - candidate.helpful
            for j, activation in enumerate(h):
                delta = error * outer[j] * (1 - activation * activation)
                outer[j] -= 0.035 * error * activation
                for i, value in enumerate(v):
                    inner[j][i] -= 0.035 * delta * value
            outer[-1] -= 0.035 * error
    return predict


def frequency(rows):
    outcomes = defaultdict(Counter)
    for row in rows:
        for c in row:
            outcomes[c.x[:3]][c.helpful] += 1

    def predict(x):
        counts = outcomes[x[:3]]
        return (counts[True] + 1) / (sum(counts.values()) + 2)
    return predict


def run():
    earlier = list(corpus(0, 24))
    stable = list(corpus(1000, 40))
    shifted = list(corpus(2000, 40, drift=True))
    rankers = {"recent": lambda x: x[-1], "linear": fit(earlier, 0, 73),
               "frequency": frequency(earlier)}
    rankers.update({f"neural-{seed}": fit(earlier, 8, seed) for seed in (73, 91, 137)})
    scores = {}
    for partition, cases in (("stable", stable), ("hidden-reversal", shifted)):
        scores[partition] = {}
        for name, scorer in rankers.items():
            correct = sum(max(row, key=lambda c: scorer(c.x)).helpful for row in cases)
            scores[partition][name] = {"helpful_top1": correct, "wrong_top1": len(cases) - correct}
    return {"synthetic": True, "train_cases": len(earlier), "test_cases_per_partition": len(stable),
            "scores": scores}


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
