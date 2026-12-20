"""Budgeted two-step diagnostics, with a separately scored regression oracle."""
from collections import Counter
from dataclasses import dataclass
from fractions import Fraction
from itertools import product
import json

BUDGET = 3
ARMS = ("cheapest-fixed", "greedy", "diagnose-then-check", "lookahead")
MODES = ("A", "B", "none")


@dataclass(frozen=True)
class World:
    failure: str
    diagnostic: str | None


# Equal weights by repetition. The planner cannot see scoring worlds.
PRIOR = tuple(World(cause, cause) for cause in ("A", "A", "A", "B", "B", "B", "none", "none"))


@dataclass(frozen=True)
class Check:
    name: str
    cost: int


def observe(world, check):
    if check.name == "diagnostic":
        return world.diagnostic
    if check.name == "broad":
        return world.failure != "none"
    return world.failure == check.name


def detect(check, output):
    return check.name != "diagnostic" and output is True


def affordable(menu, budget):
    return tuple(c for c in menu if 0 < c.cost <= budget)


def probability(check, belief):
    return Fraction(sum(detect(check, observe(world, check)) for world in belief), len(belief))


def exact_value(belief, menu, budget, depth):
    options = affordable(menu, budget) if depth else ()
    if not options:
        return Fraction(0), None
    scores = []
    for check in options:
        partitions = {}
        for world in belief:
            partitions.setdefault(observe(world, check), []).append(world)
        value = Fraction(0)
        remaining = tuple(c for c in menu if c is not check)
        for result, group in partitions.items():
            reach = Fraction(len(group), len(belief))
            continuation = (Fraction(1) if detect(check, result) else
                            exact_value(group, remaining, budget - check.cost, depth - 1)[0])
            value += reach * continuation
        scores.append((value, check))
    return max(scores, key=lambda row: (row[0], -row[1].cost))


def select(policy, belief, menu, budget, depth):
    options = affordable(menu, budget)
    if not options:
        return None
    if policy == "cheapest-fixed":
        return min(options, key=lambda c: c.cost)
    if policy == "lookahead":
        return exact_value(belief, menu, budget, depth)[1]
    if policy == "diagnose-then-check" and depth > 1:
        cheap_diagnostic = next((c for c in options if c.name == "diagnostic"), None)
        if cheap_diagnostic and not any(c.name == "broad" for c in options):
            return cheap_diagnostic
    return max(options, key=lambda c: (probability(c, belief) / c.cost, -c.cost))


def trial(policy, world, menu):
    belief, spent, learned = PRIOR, 0, True
    for depth in (2, 1):
        check = select(policy, belief, menu, BUDGET - spent, depth)
        if check is None:
            break
        spent += check.cost
        result = observe(world, check)
        if detect(check, result):
            return True, spent, learned
        menu = tuple(c for c in menu if c is not check)
        if policy != "cheapest-fixed":
            compatible = tuple(w for w in belief if observe(w, check) == result)
            if compatible:
                belief = compatible
            else:
                # Unexpected evidence invalidates the model. Spend what's
                # left using a cheap fixed policy, not a stale posterior.
                policy = "cheapest-fixed"
                learned = False
    return False, spent, learned


def run():
    scores = {}
    for shape, broad_cost, mode in (
        ("truthful", 4, "true"),
        ("broad-affordable", 3, "true"),
        ("invisible-mirror", 4, "mirror"),
        ("explicit-no-signal", 4, "none"),
    ):
        by_arm = {arm: Counter() for arm in ARMS}
        for failure, swapped in product(MODES, (False, True)):
            tag = (None if mode == "none" else
                   {"A": "B", "B": "A", "none": "none"}[failure] if mode == "mirror" else failure)
            world = World(failure, tag)
            checks = [Check("diagnostic", 1), Check("A", 2), Check("B", 2), Check("broad", broad_cost)]
            if swapped:
                checks[1:3] = reversed(checks[1:3])
            for arm in ARMS:
                caught, spent, accepted_signal = trial(arm, world, tuple(checks))
                by_arm[arm]["detection_opportunities"] += failure != "none"
                by_arm[arm]["detected"] += caught
                by_arm[arm]["cost_units"] += spent
                by_arm[arm]["unexpected_evidence_fallbacks"] += not accepted_signal
        scores[shape] = by_arm
    return {"synthetic_only": True, "max_checks": 2, "budget_units": BUDGET, "results": scores}


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
