"""Paired restart wiring check with a scripted agent; not a model benchmark."""
import argparse
from collections import Counter
from dataclasses import dataclass
import json
from pathlib import Path
import re
import runpy
import subprocess
import sys
from tempfile import TemporaryDirectory

from atlas.store import Evidence, Query, Store

ARMS = ("no-memory", "flat-lexical", "exact-scope")
EXPRESSIONS = {"identity": "x", "double": "x * 2", "increment": "x + 1", "magnitude": "abs(x)"}
PUBLIC_BUDGET = 768


@dataclass(frozen=True)
class Note:
    event: Evidence
    text: str


@dataclass(frozen=True)
class Case:
    name: str
    workspace: str
    version: str
    expected: str
    notes: tuple[Note, ...]

    @property
    def topic(self):
        return "repair normalize regression"


def fixtures():
    for family in ("prior-failure", "changed-input", "rare-old", "no-history"):
        for i, expected in enumerate(("double", "increment", "magnitude")):
            workspace = f"fixture-{family}-{i}"
            version = "v2"
            notes = []

            def add(ref, action, note, *, topic="repair normalize regression",
                    scope="project", verified=True):
                event = Evidence(f"event-{len(notes):03}", workspace, topic, scope,
                                 (("version", ref),), action, verified)
                notes.append(Note(event, note))

            if family == "prior-failure":
                add(version, expected, "earlier attempt verified against the fixture")
            elif family == "changed-input":
                add("v1", expected, "repair normalize regression in the older revision")
                expected = "identity"
            elif family == "rare-old":
                add(version, expected, "older run: expected values checked")
                for _ in range(32):
                    add(version, "identity", "repair normalize regression notes", topic="other task")
            else:
                expected = "identity"
            add(version, "magnitude", "repair normalize regression PRIVATE_MARKER",
                scope="revoked")
            yield Case(f"{family}-{i}", workspace, version, expected, tuple(notes))


def allowed(workspace, scope):
    return workspace.startswith("fixture-") and scope in (None, "project")


def pack(notes, prompt, budget=PUBLIC_BUDGET):
    if budget < 2:
        raise ValueError("packet must fit the empty JSON array")
    selected = []
    for note in notes:
        proposed = selected + [note]
        if len(encoded(proposed)) <= budget:
            selected = proposed
    return {"task": prompt, "hints": selected}


def encoded(payload):
    return json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def tokens(value):
    return set(re.findall(r"[a-z]+", value.lower()))


def hint(event, text):
    return {"id": event.event_id, "action": event.claim, "version": dict(event.inputs).get("version"),
            "note": text}


def packets(case, database):
    # The store is written once in session A and reopened after closing it.
    writer = Store(database, can_read=allowed)
    try:
        for note in case.notes:
            writer.record(note.event)
    finally:
        writer.close()
    visible = [n for n in case.notes
               if allowed(n.event.workspace, None)
               and allowed(n.event.workspace, n.event.scope) and n.event.verified]
    by_id = {n.event.event_id: n for n in visible}
    query_terms = tokens(case.topic)
    ranked = sorted(visible, key=lambda n: (
        -len(query_terms & tokens(n.text)), n.event.event_id
    ))
    reader = Store(database, can_read=allowed)
    try:
        found = reader.recall(Query(case.workspace, case.topic, (("version", case.version),)))
    finally:
        reader.close()
    exact = [hint(by_id[found.evidence_id].event, by_id[found.evidence_id].text)] if found.evidence_id else []
    return {"no-memory": pack([], case.topic),
            "flat-lexical": pack([hint(n.event, n.text) for n in ranked], case.topic),
            "exact-scope": pack(exact, case.topic)}


def scripted_agent(payload, workspace):
    # Exercise the same exact entry point per arm. The expected patch is absent
    # from the input; the public dry run is not a sealed evaluation.
    proposal = next((item["action"] for item in payload["hints"]
                     if item["action"] in EXPRESSIONS), "identity")
    (workspace / "solution.py").write_text(
        "def normalize(x):\n    return " + EXPRESSIONS[proposal] + "\n", encoding="utf-8")
    return {"proposed": proposal}


def grade(workspace, expected):
    solution = runpy.run_path(str(workspace / "solution.py"))["normalize"]
    expected_fn = {"identity": lambda x: x, "double": lambda x: x * 2,
                   "increment": lambda x: x + 1, "magnitude": abs}[expected]
    return all(solution(x) == expected_fn(x) for x in (-11, -1, 0, 2, 9))


def run():
    results = []
    root = Path(__file__).resolve().parents[1]
    with TemporaryDirectory() as directory:
        scratch = Path(directory)
        for case in fixtures():
            task = scratch / case.name
            task.mkdir()
            inputs = packets(case, task / "history.sqlite")
            for arm in ARMS:
                checkout = task / arm
                checkout.mkdir()
                (checkout / "solution.py").write_text("def normalize(x):\n    return x\n")
                request = inputs[arm]
                if b"PRIVATE_MARKER" in encoded(request):
                    raise RuntimeError("revoked evidence in packet")
                proc = subprocess.run(
                    [sys.executable, "-m", "tools.restart_dry_run", "--worker", str(checkout)],
                    input=encoded(request), cwd=root, capture_output=True, check=True, timeout=10)
                choice = json.loads(proc.stdout)
                results.append({"case": case.name, "arm": arm, "passed": grade(checkout, case.expected),
                                "memory_bytes": len(encoded(request["hints"])),
                                "candidate": choice["proposed"]})
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--worker", type=Path)
    args = parser.parse_args()
    if args.worker is not None:
        print(json.dumps(scripted_agent(json.load(sys.stdin), args.worker)))
    else:
        rows = run()
        total = Counter(row["arm"] for row in rows if row["passed"])
        print(json.dumps({"scripted_only": True, "cases": len(rows) // len(ARMS),
                          "passes": {arm: total[arm] for arm in ARMS}, "trials": rows}, indent=2))


if __name__ == "__main__":
    main()
