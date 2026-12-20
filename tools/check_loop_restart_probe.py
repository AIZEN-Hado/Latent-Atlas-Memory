"""End-to-end wiring on controlled Rich behavior, with independent grading."""
import argparse
from dataclasses import asdict
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from atlas.check_loop import CheckJob, run_batch
from atlas.store import Evidence, Store
from atlas.transition_memory import TransitionMemory
from tools.persisted_receipt_probe import GROUPS, OVERRIDE, RICH, contract, values
from tools.runtime_receipts_probe import fixture, run_check, snapshot
from tools.cross_repo_restart_pilot import archive

WORKSPACE = "rich-loop-fixture"
PREDICTION_CONTEXT = "theme-check-v1:" + RICH.rev
FEATURES = {"alert": (1, 0), "info": (0, 1)}
ORDER = ("info", "alert")


def invoke(mode, store, root, package, *, learn=False, no_live=False,
           environment=None, unknown=False, example=None):
    env = {OVERRIDE: environment} if environment is not None else {}
    jobs = [
        CheckJob(group, FEATURES[group], 1, contract(group),
                 lambda group=group: values(root, group, env, unknown),
                 lambda group=group: run_check(package, root, group, env)[0]["passed"],
                 not no_live)
        for group in ORDER
    ]
    state = TransitionMemory(PREDICTION_CONTEXT) if learn else None
    if state is not None:
        for group in ORDER:
            event = store.history("training:" + group)
            if (event is not None and event.verified and event.workspace == WORKSPACE
                    and event.topic == "verified-fixture-outcome"
                    and ("prediction-context", PREDICTION_CONTEXT) in event.inputs
                    and ("group", group) in event.inputs and event.claim in {"0", "1"}):
                state.observe(PREDICTION_CONTEXT, FEATURES[group], int(event.claim))
    result = run_batch(store, WORKSPACE, "receipt-fixture", jobs,
                       budget=2 if mode == "seed" else 1,
                       context=PREDICTION_CONTEXT, state=state)
    if mode == "seed":
        if any(row.status != "live-pass" or not row.receipt_written for row in result.results):
            raise RuntimeError("clean baseline did not produce verified passes")
        if example is None:
            raise ValueError("seed requires a verified earlier training fixture")
        for group in ORDER:
            observed = run_check(package, example, group, {})[0]["passed"]
            # The fixture's explicit inputs are retained alongside the outcome
            # as evidence. The prediction uses only its scoped group behavior.
            store.record(Evidence("training:" + group, WORKSPACE, "verified-fixture-outcome",
                                  "training-fixture", (("prediction-context", PREDICTION_CONTEXT),
                                  ("group", group), *snapshot(example)), str(int(not observed)), True))
    return asdict(result)


def child(mode, db, root, package, **options):
    args = [sys.executable, "-m", "tools.check_loop_restart_probe", "--worker", mode,
            "--database", str(db), "--root", str(root), "--package", str(package)]
    for key, val in options.items():
        if val:
            args.append("--" + key.replace("_", "-"))
            if type(val) is not bool:
                args.append(str(val))
    r = subprocess.run(args, capture_output=True, check=True, timeout=30, text=True)
    return json.loads(r.stdout)


def run(cache):
    scenarios = (
        ("unchanged", {}, {}, set()),
        ("both-invalidated-alert-fails", {"red.ini": "[styles]\napp = blue\n",
                                         "green.ini": "[styles]\napp=green\n"}, {}, {"alert"}),
        ("both-invalidated-info-fails", {"red.ini": "[styles]\napp=red\n",
                                        "green.ini": "[styles]\napp = blue\n"}, {}, {"info"}),
        ("unknown-env", {}, {"environment": "blue.ini", "unknown": True}, {"alert"}),
        ("no-live-authorization", {"red.ini": "[styles]\napp = blue\n"},
         {"no_live": True}, {"alert"}),
    )
    out = []
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        package = root / "package"
        for name, content in archive(RICH, cache).items():
            dest = package / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(content)
        baseline = root / "baseline"
        example = root / "earlier-observation"
        fixture(baseline, {})
        fixture(example, {"red.ini": "[styles]\napp = blue\n"})

        # Keep each arm/case ledger separate so one arm cannot warm the other.
        seed_db = root / "seed.sqlite"
        child("seed", seed_db, baseline, package, example=example)
        seed_bytes = seed_db.read_bytes()  # All connections closed after subprocess exit.
        for label, changes, opts, expected in scenarios:
            folder = root / label
            fixture(folder, changes)
            env = {OVERRIDE: opts["environment"]} if "environment" in opts else {}
            truth = {g: run_check(package, folder, g, env)[0]["passed"] for g in GROUPS}
            if {group for group, passed in truth.items() if not passed} != expected:
                raise RuntimeError("oracle did not reproduce controlled fixture")
            for arm in ("fixed", "outcome-state"):
                db = root / f"{label}-{arm}.sqlite"
                db.write_bytes(seed_bytes)
                result = child("recover", db, folder, package, learn=arm == "outcome-state", **opts)
                statuses = {r["job"]: r["status"] for r in result["results"]}
                out.append({"scenario": label, "arm": arm, "spent": result["spent"],
                            "detections": sum(s == "live-fail" and not truth[k] for k, s in statuses.items()),
                            "stale_passes": sum(s in ("live-pass", "verified-cache-pass") and not truth[k]
                                                for k, s in statuses.items()),
                            "results": result["results"]})
    return {"pin": RICH.rev, "per_recovery_budget": 1, "rows": out}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cache", type=Path, default=Path(".atlas/corpus"))
    p.add_argument("--worker", choices=("seed", "recover"))
    for name in ("root", "package", "database", "example"):
        p.add_argument("--" + name, type=Path)
    p.add_argument("--learn", action="store_true")
    p.add_argument("--no-live", action="store_true")
    p.add_argument("--environment")
    p.add_argument("--unknown", action="store_true")
    args = p.parse_args()
    if args.worker:
        s = Store(args.database, can_read=lambda w, scope: w == WORKSPACE
                  and scope in (None, "receipt-fixture", "training-fixture"))
        try:
            result = invoke(args.worker, s, args.root, args.package, learn=args.learn,
                            no_live=args.no_live, environment=args.environment,
                            unknown=args.unknown, example=args.example)
        finally:
            s.close()
    else:
        result = run(args.cache)
    print(json.dumps(result, indent=2))
