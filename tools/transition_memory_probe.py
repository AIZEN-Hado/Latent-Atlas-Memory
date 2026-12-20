"""Controlled outcome-state probe using synthetic executable checks."""
from collections import Counter
from itertools import product
import json

from atlas.transition_memory import TransitionMemory


def evaluate(flags, action):
    # An executable checker for the synthetic two-behavior workload.
    checks = [lambda flag=flag: flag == 0
              for flag, repetitions in zip(flags, action) for _ in range(repetitions)]
    return sum(not check() for check in checks)


def run():
    by_case = {}
    for name, prior, query, context, reverse in (
        ("one-observation", [(1, 1)], (2, 2), "original", False),
        ("full-rank-mixed", [(1, 1), (1, 0)], (1, 2), "original", False),
        ("unknown-direction", [(1, 1)], (1, 0), "original", False),
        ("changed-context", [(1, 1), (1, 0)], (1, 2), "new", True),
        ("invisible-reversal", [(1, 1), (1, 0)], (1, 2), "original", True),
    ):
        scores = {arm: Counter() for arm in ("global-prior", "exact-action", "numerical-state")}
        for flags in product((0, 1), repeat=2):
            state = TransitionMemory("original")
            recorded = {}
            for action in prior:
                observed = evaluate(flags, action)
                recorded[action] = observed
                state.observe("original", action, observed)
            current = tuple(1 - value for value in flags) if reverse else flags
            truth = evaluate(current, query)
            answers = {"global-prior": sum(query) / 2,
                       "exact-action": recorded.get(query) if context == "original" else None,
                       "numerical-state": state.predict(context, query)}
            for arm, answer in answers.items():
                scores[arm]["abstain" if answer is None else "correct" if answer == truth else "wrong"] += 1
        by_case[name] = scores
    return {"synthetic_only": True, "cases_per_shape": 4, "scores": by_case}


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
