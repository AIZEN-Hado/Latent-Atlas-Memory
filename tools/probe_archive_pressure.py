"""Visible archive scaling probe: keep one old verified observation findable."""
import argparse
import json
from pathlib import Path
import sqlite3
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter_ns

from atlas.store import Evidence, Query, State, Store

WORKSPACE, TOPIC = "fixture-workspace", "build-check"
BODY = "old verified observation; scope intact"
PAYLOAD = "fictional later result about formatting and workspace recovery " * 3


def seed(path, count, scope_count):
    store = Store(path, can_read=lambda workspace, scope: True)
    store.record(Evidence("old", WORKSPACE, TOPIC, "readable", (("rev", "old"),), BODY, True))
    store.close()
    with sqlite3.connect(path) as db:
        # Use one batch transaction to generate the archive, not measure ingest.
        db.executemany("INSERT INTO episode VALUES (?, ?, ?, ?, ?, ?, ?)",
                       ((f"new-{i}", WORKSPACE, TOPIC, "archive" if scope_count == 1 else f"archive-{i % scope_count:06}",
                         json.dumps([["rev", f"r{i}"]], separators=(",", ":")), PAYLOAD, 1)
                        for i in range(count)))


def outcome(store, query, wanted, wanted_id=None):
    result = store.recall(query)
    if (result.state, result.evidence_id) != (wanted, wanted_id):
        raise RuntimeError(f"wanted {wanted}, got {result.state}")


def timing(lookup, n=31):
    samples = []
    for _ in range(n):
        start = perf_counter_ns()
        lookup()
        samples.append((perf_counter_ns() - start) / 1_000)
    samples.sort()
    return {"median_us": round(median(samples), 1), "p95_us": round(samples[29], 1)}


def probe(path, count, scope_count):
    seed(path, count, scope_count)
    exact = Query(WORKSPACE, TOPIC, (("rev", "old"),), max_chars=96)
    absent = Query(WORKSPACE, TOPIC, (("rev", "no-such-revision"),), max_chars=96)
    scopes = {None, "readable"}
    check_access = lambda workspace, scope: workspace == WORKSPACE and scope in scopes
    db = Store(path, can_read=check_access)
    try:
        cases = {"exact": timing(lambda: outcome(db, exact, State.APPLICABLE, "old")),
                 "stale": timing(lambda: outcome(db, absent, State.STALE))}
        scopes.remove("readable")
        cases["revoked"] = timing(lambda: outcome(db, absent, State.UNKNOWN))
        scopes.add("readable")
    finally:
        db.close()

    def reopened():
        other = Store(path, can_read=check_access)
        try:
            outcome(other, exact, State.APPLICABLE, "old")
        finally:
            other.close()

    cases["new_connection_exact"] = timing(reopened)
    return {"distractors": count, "distractor_scopes": scope_count, "archive_bytes": path.stat().st_size,
            "returned_chars": len(BODY) + len("old"), "lookups": cases}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--sizes", nargs="+", type=int, default=[1000, 10000, 100000])
    p.add_argument("--scopes", type=int, default=1)
    args = p.parse_args()
    if any(size < 0 for size in args.sizes) or args.scopes < 1:
        p.error("sizes must be nonnegative and scope count must be positive")
    with TemporaryDirectory() as directory:
        print(json.dumps([probe(Path(directory) / f"{i}.db", size, args.scopes)
                          for i, size in enumerate(args.sizes)], indent=2))


if __name__ == "__main__":
    main()
