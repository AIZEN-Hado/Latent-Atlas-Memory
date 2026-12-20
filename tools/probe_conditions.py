"""Engine smoke probe. These visible synthetic fixtures are not the sealed eval."""
from collections import Counter
from itertools import product
import random

from atlas.conditions import Outcome, fit

FIELDS = ("lock", "tool", "mode", "layout")
VALUES = (("on", "off"), ("new", "old"), ("fast", "safe"), ("flat", "nested"))


def episodes(seed, scenario, training):
    rng = random.Random(seed)
    workspaces = range(5) if training else range(5, 8)
    for index in workspaces:
        settings = list(product(*VALUES))
        rng.shuffle(settings)
        for lock, tool, mode, layout in settings:
            if training and scenario == "confounded" and (lock == "on") != (mode == "fast"):
                continue
            if not training and scenario == "novel-tool" and tool == "old":
                tool = "next"
            passed = lock == "on" and tool != "old"
            if not training and scenario == "hidden-shift":
                passed = not passed
            yield Outcome(str(index), dict(zip(FIELDS, (lock, tool, mode, layout))), passed)


def nearest(rows, query):
    return max(enumerate(rows), key=lambda entry: (
        sum(entry[1].fields[k] == query.fields[k] for k in FIELDS), entry[0]
    ))[1].passed


def run(seeds=20):
    metrics = {}
    for scenario in ("stable", "confounded", "novel-tool", "hidden-shift"):
        by_method = metrics[scenario] = {}
        for seed in range(seeds):
            train = list(episodes(seed, scenario, True))
            model = fit(train, FIELDS)
            majority = sum(r.passed for r in train) > len(train) / 2
            for row in episodes(seed, scenario, False):
                for name, guess in [
                    ("exact-workspace", None),  # test workspace never present in training
                    ("majority", majority),
                    ("nearest", nearest(train, row)),
                    ("guard", model.predict(row.fields)),
                ]:
                    counts = by_method.setdefault(name, Counter())
                    counts["total"] += 1
                    if guess is None:
                        counts["abstain"] += 1
                    elif guess == row.passed:
                        counts["correct"] += 1
                    else:
                        counts["wrong"] += 1
                        if guess:
                            counts["false_allow"] += 1
    return metrics


if __name__ == "__main__":
    print("scenario     method               correct  wrong   false_allow  abstain  total")
    for scenario, by_method in run().items():
        for method, c in by_method.items():
            print(f"{scenario:13}{method:21}{c['correct']:7}{c['wrong']:7}"
                  f"{c['false_allow']:14}{c['abstain']:9}{c['total']:7}")
