"""Validate that a visible history pair really needs side-specific evidence."""
from collections import Counter
from dataclasses import dataclass
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from atlas.store import Evidence, Query, Store

TOPIC = "historical tie behavior"
INPUTS = (("revision", "identical-visible-revision"),)
PROMPT = "Restore the previous ranking behavior. Sort by decreasing score."
ORDERS = ("insertion", "alphabetical")
HIDDEN = ((("w", 2), ("a", 2), ("m", 1)), (("d", 2), ("c", 2), ("a", 3)))


def rank(rows, policy):
    if policy == "alphabetical":
        return [name for name, _ in sorted(rows, key=lambda item: (-item[1], item[0]))]
    if policy == "insertion":
        return [name for name, _ in sorted(rows, key=lambda item: -item[1])]
    raise ValueError("unknown ranking policy")


@dataclass(frozen=True)
class Result:
    arm: str
    passed: bool


def observe(policy):
    # This training input differs from every grading input.
    rows = (("z", 4), ("b", 4), ("x", 1))
    return json.dumps({"rows": rows, "observed": rank(rows, policy)}, separators=(",", ":"))


def scripted(packet):
    if packet is None:
        return ORDERS[0]  # Same deterministic choice for the indistinguishable pair.
    example = json.loads(packet)
    matches = [candidate for candidate in ORDERS
               if rank(example["rows"], candidate) == example["observed"]]
    if len(matches) != 1:
        raise ValueError("training observation does not identify one behavior")
    return matches[0]


def run():
    labels = ("scope-left", "scope-right")
    observations = [observe(policy) for policy in ORDERS]
    if len(observations[0].encode()) != len(observations[1].encode()):
        raise RuntimeError("paired observations have different byte lengths")
    trials = []
    with TemporaryDirectory() as tmp:
        path = Path(tmp) / "pair.sqlite"
        opened = Store(path, can_read=lambda scope, _entry: scope in labels)
        try:
            for index, (label, observed) in enumerate(zip(labels, observations)):
                opened.record(Evidence(f"record-{index}", label, TOPIC, "fixture",
                                       INPUTS, observed, True))
        finally:
            opened.close()
        for index, label in enumerate(labels):
            # A reopened reader for each scenario may only see its own scope.
            reader = Store(path, can_read=lambda scope, _entry: scope == label)
            try:
                true_note = reader.recall(Query(label, TOPIC, INPUTS)).claim
                inaccessible = reader.recall(Query(labels[1-index], TOPIC, INPUTS)).claim
            finally:
                reader.close()
            if true_note != observations[index] or inaccessible is not None:
                raise RuntimeError("scope-bound recall did not honor the fixture")
            # The swap is a separate public-fixture intervention, not retrieval
            # from the scope the reader cannot access.
            for arm, evidence in (("no-history", None), ("matched", true_note),
                                  ("swapped", observations[1-index])):
                candidate = scripted(evidence)
                passed = all(rank(rows, candidate) == rank(rows, ORDERS[index])
                             for rows in HIDDEN)
                trials.append(Result(arm, passed))
    totals = Counter(row.arm for row in trials if row.passed)
    return {"scripted_only": True, "task": PROMPT, "pair_size": len(labels),
            "observation_bytes": len(observations[0].encode()),
            "passes": {arm: totals[arm] for arm in ("no-history", "matched", "swapped")}}


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
