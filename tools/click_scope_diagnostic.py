"""Check-routing probe on two controlled regressions in pinned Click source."""
import ast
from collections import Counter
from dataclasses import dataclass
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from tools.restart_click_pilot import REV, SOURCE, TASKS, check, patched, source_archive

ARMS = ("fixed", "scope-only", "revision-guarded", "broad-if-affordable")
BUDGET = 3


@dataclass(frozen=True)
class Receipt:
    digest: str
    all_passed: bool


def digest(source):
    return sha256(source.encode()).hexdigest()


def classify_delta(earlier, current):
    def bodies(source):
        return {n.name: ast.get_source_segment(source, n)
                for n in ast.parse(source).body if isinstance(n, ast.FunctionDef)}
    before, after = bodies(earlier), bodies(current)
    return tuple(t.function for t in TASKS if before[t.function] != after[t.function])


def route(arm, order, can_broad, receipt, earlier, current):
    """Return selected checks and synthetic cost, never an execution verdict."""
    if arm in ("broad-if-affordable", "revision-guarded") and can_broad:
        return order, BUDGET
    if arm == "fixed" or arm == "broad-if-affordable":
        return order[:1], 2
    if arm == "revision-guarded" and not (
            receipt is not None and receipt.all_passed and receipt.digest == digest(earlier)):
        return order[:1], 2
    touched = classify_delta(earlier, current)
    return (touched if len(touched) == 1 else order[:1]), BUDGET


def run(cache):
    files = source_archive(cache)
    original = files[SOURCE].decode()
    lookup = {t.function: t for t in TASKS}
    # Both harmless rewrites are independently run through the same grader.
    harmless = ('row + (("",) * (col_count - len(row)))', 'term_len((col))')
    rows = []
    with TemporaryDirectory() as temp:
        root = Path(temp)

        def measured(source, prefix):
            prefix.mkdir()
            return {t.function: all(check(files, prefix / t.function, source, t, t.hidden))
                    for t in TASKS}

        good = measured(original, root / "clean")
        if not all(good.values()):
            raise RuntimeError("pinned clean control failed")
        clean_receipt = Receipt(digest(original), True)
        for i, task in enumerate(TASKS):
            rewrite = patched(original, task, harmless[i])
            if not all(measured(rewrite, root / f"harmless-{i}").values()):
                raise RuntimeError("supposed harmless edit failed")
            faulty = patched(original, task, task.mutation)
            failed_then = measured(faulty, root / f"source-fault-{i}")
            if {k for k, ok in failed_then.items() if not ok} != {task.function}:
                raise RuntimeError("controlled mutation did not isolate its target")
            other = TASKS[1-i]
            retained = patched(faulty, other, harmless[1-i])
            broad_change = patched(faulty, other, other.mutation)
            fixture = (
                ("fresh", original, faulty, clean_receipt, {task.function}),
                ("preexisting", faulty, retained, Receipt(digest(faulty), False), {task.function}),
                ("stale-receipt", faulty, retained, clean_receipt, {task.function}),
                ("two-failures", original, broad_change, clean_receipt, set(lookup)),
                ("clean-edit", original, rewrite, clean_receipt, set()),
            )
            for shape, earlier, current, receipt, expected in fixture:
                scores = measured(current, root / f"{shape}-{i}")
                faults = {k for k, ok in scores.items() if not ok}
                if faults != expected:
                    raise RuntimeError("independent behavioral grader disagreed with fixture")
                for reversed_order, can_broad in product((False, True), repeat=2):
                    order = tuple(lookup) if not reversed_order else tuple(reversed(lookup))
                    for arm in ARMS:
                        selected, cost = route(arm, order, can_broad, receipt, earlier, current)
                        rows.append({"shape": shape, "target": task.function,
                                     "broad_affordable": can_broad, "arm": arm,
                                     "affected_groups": len(faults),
                                     "found_groups": sum(not scores[key] for key in selected),
                                     "cost_units": cost})
    summary = {}
    for row in rows:
        shape = f"{row['shape']}/broad={row['broad_affordable']}"
        c = summary.setdefault(shape, {}).setdefault(row["arm"], Counter())
        c["trials"] += 1
        c["affected_groups"] += row["affected_groups"]
        c["found_groups"] += row["found_groups"]
        c["cost_units"] += row["cost_units"]
    return {"click_pin": REV, "costs_are_simulated": True, "summary": summary, "trials": rows}


if __name__ == "__main__":
    print(json.dumps(run(Path(".atlas/corpus")), indent=2))
