"""Close the scoped-memory pilot with a strong durable replay baseline."""
from functools import lru_cache
import json
from pathlib import Path
from random import Random
import sqlite3
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter_ns

from atlas.precedence_state import PrecedenceState

N = 8
ROLES = tuple(map(str, range(N)))
COMMON = """
CREATE TABLE event (scope INTEGER, a INTEGER, b INTEGER, add_edge INTEGER);
CREATE TABLE edge (scope INTEGER, a INTEGER, b INTEGER,
                   PRIMARY KEY(scope, a, b)) WITHOUT ROWID;
"""


def connect(path):
    return sqlite3.connect(path)


def edges(db, scope):
    return tuple(db.execute("SELECT a,b FROM edge WHERE scope=?", (scope,)))


def replay(pairs, active):
    # Independent oracle and indexed baseline: do not invoke the compiler.
    out = [set() for _ in range(N)]
    for a, b in pairs:
        out[a].add(b)
    closure = []
    for source in range(N):
        seen, pending = set(), list(out[source])
        while pending:
            v = pending.pop()
            if v not in seen:
                seen.add(v)
                pending.extend(out[v] - seen)
        if source in seen:
            return None
        closure.append(seen)
    found = [v for v in active if set(active)-{v} <= closure[v]]
    return found[0] if len(found) == 1 and pairs else None


def validate(db, scope):
    rows = PrecedenceState.compile("local", ROLES,
                                   (("local", str(a), str(b)) for a,b in edges(db, scope))).reach
    db.execute("INSERT OR REPLACE INTO state VALUES (?,?)", (scope, bytes(rows)))


def ingest(db, events, materialized):
    for pos in range(0, len(events), 256):
        batch = events[pos:pos+256]
        with db:
            db.executemany("INSERT INTO event VALUES (?,?,?,?)", batch)
            for scope, a, b, add in batch:
                if add:
                    db.execute("INSERT OR IGNORE INTO edge VALUES (?,?,?)", (scope,a,b))
                else:
                    db.execute("DELETE FROM edge WHERE scope=? AND a=? AND b=?", (scope,a,b))
            if materialized:
                for scope in sorted({event[0] for event in batch}):
                    validate(db, scope)


def query(db, materialized, scope, active):
    if materialized:
        row = db.execute("SELECT rows FROM state WHERE scope=?", (scope,)).fetchone()
        if not row or not any(row[0]):
            return None
        result = PrecedenceState("local", ROLES, tuple(row[0])).winner("local", tuple(map(str, active)))
        return None if result is None else int(result)
    return replay(edges(db, scope), active)


def elapsed(start):
    return (perf_counter_ns()-start)/1e6


def read(path, materialized, queries, cache):
    started = perf_counter_ns()
    db = connect(path)
    try:
        lookup = lambda k,a: query(db, materialized, k,a)
        if cache:
            lookup = lru_cache(maxsize=256)(lookup)
        first = lookup(*queries[0])
        first_ms = elapsed(started)
        answers = [first, *(lookup(k,a) for k,a in queries[1:])]
        return answers, first_ms, elapsed(started)
    finally:
        db.close()


def workload(scopes):
    events = [(k, i % 7, i % 7+1, 1) for k in range(scopes) for i in range(32)]
    updates = [(k, 7, 0, 1) if k % 3 == 0 else (k, 3, 4, 0) if k % 3 == 1
               else (k, 0, 1, 1) for k in range(scopes)]
    rng = Random(274)
    pool = [(rng.randrange(scopes), (0,7)) for _ in range(127)]
    # Unknown revision keys are deliberately never normalized to a nearby key.
    pool += [(scopes+1, (0,7))]
    return events, updates, tuple(pool*4)


def trial(path, materialized, events, updates, queries):
    start = perf_counter_ns()
    with connect(path) as db:
        db.executescript(COMMON)
        if materialized:
            db.execute("CREATE TABLE state (scope INTEGER PRIMARY KEY, rows BLOB NOT NULL)")
        ingest(db, events, materialized)
    db.close()
    build_ms = elapsed(start)
    before, _, _ = read(path, materialized, queries, False)
    start = perf_counter_ns()
    with connect(path) as db:
        ingest(db, updates, materialized)
    db.close()
    update_ms = elapsed(start)
    after, first_ms, read_ms = read(path, materialized, queries, False)
    cached, _, cache_ms = read(path, materialized, queries, True)
    if after != cached:
        raise RuntimeError("cache changed results")
    with connect(path) as db:
        if db.execute("PRAGMA integrity_check").fetchone() != ("ok",):
            raise RuntimeError("database integrity check failed")
        if db.execute("SELECT COUNT(*) FROM event").fetchone() != (len(events)+len(updates),):
            raise RuntimeError("archive was not preserved")
    db.close()
    return (before, after), {"build_ms":build_ms,"update_ms":update_ms,"first_ms":first_ms,
                             "read_ms":read_ms,"cached_ms":cache_ms,"disk_bytes":path.stat().st_size}


def run():
    results = {}
    with TemporaryDirectory() as tmp:
        for n in (32, 512, 4096):
            events, updates, queries = workload(n)
            rows = {"indexed": [], "compiled": []}
            for repeat in range(3):
                expected = ([0 if k<n else None for k,_ in queries],
                            [0 if k<n and k%3 == 2 else None for k,_ in queries])
                for compiled in ((False, True) if repeat%2==0 else (True, False)):
                    label = "compiled" if compiled else "indexed"
                    observed, row = trial(Path(tmp)/f"{n}-{repeat}-{label}.db", compiled, events, updates, queries)
                    if observed != expected:
                        raise RuntimeError(f"outcome parity or scope invariant failed for {label}")
                    rows[label].append(row)
            results[n] = {"events":len(events),"queries_per_phase":len(queries),
                          "verified_decisions": sum(x is not None for x in expected[1]),
                          "abstentions":sum(x is None for x in expected[1]),
                          "samples":rows,"medians":{arm:{k:median(r[k] for r in values)
                                                        for k in values[0]}
                                                    for arm,values in rows.items()}}
    return results


if __name__ == "__main__":
    print(json.dumps(run(), indent=2, sort_keys=True))
