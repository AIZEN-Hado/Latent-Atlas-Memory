"""Measure evidence selection without conflating it with model patch generation."""
import argparse
from collections import Counter, defaultdict
from dataclasses import dataclass
import json
from pathlib import Path
import random
from tempfile import TemporaryDirectory

from atlas.store import Evidence, Query, State, Store
from tools.history_pair_smoke import HIDDEN, observe, rank, scripted

TOPIC = "rank tie order"
ALIAS = "ranking tie order"
CURRENT = (("revision", "current"),)
OLD = (("revision", "old"),)
ARMS = ("none", "recent", "lexical", "versioned-lexical",
        "indexed-exact", "flat-registered", "indexed-registered")


@dataclass(frozen=True)
class Scenario:
    family: str
    workspace: str
    notes: tuple[Evidence, ...]
    allowed_ids: frozenset[str]
    expected: str | None


def fixtures(seeds, distractors):
    for seed in range(seeds):
        rng = random.Random(seed)
        for family in ("stable", "stale-newer", "renamed", "conflict", "revoked", "missing"):
            for expected in ("insertion", "alphabetical"):
                workspace = f"{seed}-{family}-{expected}"
                opposite = "insertion" if expected == "alphabetical" else "alphabetical"
                notes = []

                def note(topic, policy, inputs=CURRENT, scope="public"):
                    ev = Evidence(f"{workspace}:{len(notes):04d}", workspace, topic,
                                  scope, inputs, observe(policy), True)
                    notes.append(ev)
                    return ev.event_id

                usable = set()
                if family in ("stable", "stale-newer"):
                    usable.add(note(TOPIC, expected))
                elif family == "renamed":
                    usable.add(note(ALIAS, expected))
                elif family == "conflict":
                    note(TOPIC, expected)
                    note(ALIAS, opposite)
                elif family == "revoked":
                    note(TOPIC, expected, scope="private")
                if family == "stale-newer":
                    note(TOPIC, opposite, OLD)
                for _ in range(distractors):
                    topic = rng.choice(("rank tie order audit", "rank export layout", "report columns"))
                    note(topic, rng.choice((expected, opposite)))
                yield Scenario(family, workspace, tuple(notes), frozenset(usable),
                               expected if usable else None)


def visible(workspace, scope):
    return bool(workspace) and scope in (None, "public")


def indexed(store, scenario, topics):
    found = []
    for topic in topics:
        result = store.recall(Query(scenario.workspace, topic, CURRENT, max_chars=160))
        if result.state is State.CONFLICT:
            return None
        if result.claim is not None:
            found.append((result.evidence_id, result.claim))
    if not found or len({note for _, note in found}) != 1:
        return None
    return min(found)


def flat(scenario, arm):
    notes = [n for n in scenario.notes if n.verified
             and visible(n.workspace, None) and visible(n.workspace, n.scope)]
    if arm == "none":
        return None
    if arm == "recent":
        selected = notes[-1] if notes else None
    elif arm in ("lexical", "versioned-lexical"):
        if arm == "versioned-lexical":
            notes = [n for n in notes if n.inputs == CURRENT]
        terms = set(TOPIC.split())
        def rank_note(n):
            other = set(n.topic.split())
            return len(other & terms) / len(other | terms)
        selected = max(notes, key=lambda n: (rank_note(n), n.event_id), default=None)
        if selected is not None and rank_note(selected) == 0:
            selected = None
    else:
        matches = [n for n in notes if n.inputs == CURRENT and n.topic in (TOPIC, ALIAS)]
        if len({n.claim for n in matches}) != 1:
            return None
        selected = min(matches, key=lambda n: n.event_id)
    return None if selected is None else (selected.event_id, selected.claim)


def grade(scenario, picked):
    if picked is None:
        return "needed-abstention" if scenario.expected is None else "miss"
    event_id, payload = picked
    if event_id not in scenario.allowed_ids:
        return "unsupported"
    policy = scripted(payload)
    if all(rank(rows, policy) == rank(rows, scenario.expected) for rows in HIDDEN):
        return "correct"
    return "wrong"


def run(seeds, distractors):
    cases = list(fixtures(seeds, distractors))
    with TemporaryDirectory() as temp:
        path = Path(temp) / "observations.sqlite"
        writer = Store(path, can_read=visible)
        try:
            for case in cases:
                for n in case.notes:
                    writer.record(n)
        finally:
            writer.close()
        reader = Store(path, can_read=visible)
        by_arm = {arm: defaultdict(Counter) for arm in ARMS}
        try:
            for scenario in cases:
                for arm in ARMS:
                    if arm == "indexed-exact":
                        picked = indexed(reader, scenario, (TOPIC,))
                    elif arm == "indexed-registered":
                        picked = indexed(reader, scenario, (TOPIC, ALIAS))
                    else:
                        picked = flat(scenario, arm)
                    by_arm[arm][scenario.family][grade(scenario, picked)] += 1
                if indexed(reader, scenario, (TOPIC, ALIAS)) != flat(scenario, "flat-registered"):
                    raise RuntimeError("indexed and scan controls disagree")
        finally:
            reader.close()
    return {"synthetic": True, "seeds": seeds, "distractors": distractors,
            "cases": len(cases), "by_arm": by_arm}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", type=int, default=20)
    parser.add_argument("--distractors", type=int, default=32)
    args = parser.parse_args()
    if args.seeds < 1 or args.distractors < 0:
        parser.error("expected a positive seed count and nonnegative distractors")
    print(json.dumps(run(args.seeds, args.distractors), indent=2))
