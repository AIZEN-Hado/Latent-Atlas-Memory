"""Compare prompting-only and a verified prior-failure veto, two calls each."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess

from atlas.rejections import FailureScope, candidate_key, known_failed, record_failure
from atlas.store import Store
from tools.restart_click_pilot import (
    REPO, REV, SOURCE, TASKS, allowed, check, patched, prepare, propose, source_archive,
    validate_expression,
)

ARMS = ("prompt-only", "guard")
SCRIPTED = {"iter_rows": 'row + ("",) * (col_count - len(row))',
            "measure_table": "term_len(col)"}


def bind_scope(task, files, affected):
    # Pin the candidate's actual input bytes and its exact visible checker.
    snapshot = sha256()
    for path, data in sorted(files.items()):
        current = affected.encode() if path == SOURCE else data
        snapshot.update(path.encode() + b"\0" + sha256(current).digest())
    checker = sha256((task.imports + "\0" + task.visible).encode()).hexdigest()
    return FailureScope(REPO, task.function, snapshot.hexdigest(), checker)


def experiment(cache, model, port, seed):
    files = source_archive(cache)
    results = []
    with TemporaryDirectory() as tmp:
        for task in TASKS:
            root = Path(tmp) / task.function
            root.mkdir()
            original, packets, session_a_note = prepare(files, task, root, structured_negative=True)
            scope = bind_scope(task, files, patched(original, task, task.mutation))
            expected = check(files, root / "expected", original, task, (task.visible,),
                             report_value=True)
            for arm in ARMS:
                prefix = root / arm
                prefix.mkdir()
                db = prefix / "failures.sqlite"
                writer = Store(db, can_read=allowed)
                try:
                    record_failure(writer, scope, task.attempted, event_id="session-A",
                                   access_scope="public")
                finally:
                    writer.close()
                store = Store(db, can_read=allowed)
                try:
                    passed = False
                    feedback = None
                    events = []
                    for attempt in range(2):
                        request = dict(packets["exact-scope"])
                        if feedback:
                            request["previous_attempt"] = feedback
                        usage = {}
                        try:
                            if model:
                                expr, usage = propose(port, model, seed + attempt, request)
                            else:
                                expr = task.attempted if attempt == 0 else SCRIPTED[task.function]
                            expr = validate_expression(expr, task)
                        except (SyntaxError, ValueError, TypeError, KeyError, IndexError):
                            feedback = "The previous response was not a permitted expression. Try another."
                            events.append({"status": "invalid", "usage": usage})
                            continue
                        seen = known_failed(store, scope, expr)
                        same_as_session_a = candidate_key(expr) == candidate_key(task.attempted)
                        event = {"expression": expr, "matches_prior_failure": seen, "usage": usage}
                        code = patched(original, task, expr)
                        if arm == "guard" and seen:
                            event["status"] = "vetoed"
                            feedback = session_a_note if same_as_session_a else (
                                "This exact candidate failed the same local check. Try a different expression."
                            )
                        else:
                            try:
                                observed = check(files, prefix / f"visible-{attempt}", code, task,
                                                 (task.visible,), report_value=True)
                                if observed != expected:
                                    event["status"] = "visible-fail"
                                    feedback = (session_a_note if same_as_session_a else
                                                f"The candidate got {observed}; expected {expected}. "
                                                "Try a different expression.")
                                    record_failure(store, scope, expr, event_id=f"session-B-{attempt}",
                                                   access_scope="public")
                                else:
                                    event["status"] = "visible-pass"
                            except (subprocess.SubprocessError, ValueError):
                                event["status"] = "check-error"
                                feedback = "The expression raised during local checking. Try another."
                        events.append(event)
                        # Don't give hidden grader output back to either arm or trigger a retry.
                        if event["status"] == "visible-pass":
                            try:
                                verdict = check(files, prefix / f"final-{attempt}", code, task, task.hidden)
                                passed = all(verdict)
                            except (subprocess.SubprocessError, ValueError):
                                event["grader_error"] = True
                            break
                    results.append({"task": task.function, "arm": arm, "passed": passed,
                                    "attempts": events})
                finally:
                    store.close()
    summary = {}
    for arm in ARMS:
        rows = [row for row in results if row["arm"] == arm]
        counts = Counter(event["status"] for row in rows for event in row["attempts"])
        summary[arm] = {
            "passed": sum(r["passed"] for r in rows), "tasks": len(rows),
            "proposal_calls": sum(counts.values()), "vetoes": counts["vetoed"],
            "known_failures_run": sum(event.get("matches_prior_failure", False)
                                      and event["status"] != "vetoed"
                                      for row in rows for event in row["attempts"]),
        }
    return {"revision": REV, "model": model, "scripted": model is None, "seed": seed,
            "summary": summary, "trials": results}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cache", type=Path, default=Path(".atlas/corpus"))
    p.add_argument("--port", type=int, default=8176)
    p.add_argument("--model")
    p.add_argument("--seed", type=int, default=73)
    args = p.parse_args()
    print(json.dumps(experiment(args.cache, args.model, args.port, args.seed), indent=2))


if __name__ == "__main__":
    main()
