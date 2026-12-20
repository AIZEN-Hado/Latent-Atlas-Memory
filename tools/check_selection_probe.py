"""Choose one executable synthetic check without certifying untested behavior."""
from collections import Counter
from dataclasses import dataclass
from fractions import Fraction
from itertools import product
import json

from atlas.transition_memory import TransitionMemory
from tools.transition_memory_probe import evaluate

BUDGET = 2
ARMS = ("cheapest", "exact-retrieval", "full-replay", "compact-state")


@dataclass(frozen=True)
class Check:
    name: str
    action: tuple[int, int]
    cost: int


def choose(checks, predict=None):
    affordable = [check for check in checks if 0 < check.cost <= BUDGET]
    if not affordable:
        return None

    def priority(check):
        prediction = None if predict is None else predict(check.action)
        return (Fraction(prediction or 0, check.cost), -check.cost)

    return max(affordable, key=priority)


def replay(context, observations, target, action):
    batch = TransitionMemory(context)
    for feature, measured in observations:
        batch.observe(context, feature, measured)
    return batch.predict(target, action)


def run():
    results = {}
    for name, features, changed, reversed_outcome in (
        ("stable-mixed", ((1, 1), (1, 0)), False, False),
        ("one-combined", ((1, 1),), False, False),
        ("changed-revision", ((1, 1), (1, 0)), True, True),
        ("hidden-reversal", ((1, 1), (1, 0)), False, True),
    ):
        counts = {arm: Counter() for arm in ARMS}
        for flags, a_cost, b_cost, joint_cost, reverse_order in product(
                product((0, 1), repeat=2), (1, 2), (1, 2), (2, 3), (False, True)):
            actual = tuple(1 - x for x in flags) if reversed_outcome else flags
            context = "current" if changed else "original"
            checks = [Check("A", (1, 0), a_cost), Check("B", (0, 1), b_cost),
                      Check("joint", (1, 1), joint_cost)]
            if reverse_order:
                checks[:2] = reversed(checks[:2])
            observations = tuple((x, evaluate(flags, x)) for x in features)
            histories = dict(observations)
            state = TransitionMemory("original")
            for x, outcome in observations:
                state.observe("original", x, outcome)
            selectors = {
                "cheapest": None,
                "exact-retrieval": histories.get if not changed else None,
                "full-replay": lambda action: replay("original", observations, context, action),
                "compact-state": lambda action: state.predict(context, action),
            }
            picks = {arm: choose(checks, selectors[arm]) for arm in ARMS}
            if picks["full-replay"] != picks["compact-state"]:
                raise RuntimeError("same-evidence replay and compact state diverged")
            can_detect = any(evaluate(actual, ch.action) for ch in checks if ch.cost <= BUDGET)
            for arm, check in picks.items():
                measured = evaluate(actual, check.action) if check else 0
                counts[arm]["scenarios"] += 1
                counts[arm]["opportunities"] += bool(can_detect)
                counts[arm]["detected"] += bool(measured)
                counts[arm]["missed"] += bool(can_detect and not measured)
                counts[arm]["cost_units"] += check.cost if check else 0
        results[name] = counts
    return {"synthetic_only": True, "budget_units": BUDGET, "one_check": True, "results": results}


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
