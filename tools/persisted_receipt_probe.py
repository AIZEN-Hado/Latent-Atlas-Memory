"""Run a matched Rich outcome with separate writer and recovery processes."""
import argparse
from collections import Counter
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from atlas.check_receipts import CheckContract, record_check, reusable_pass
from atlas.store import Store
from tools.cross_repo_restart_pilot import archive
from tools.runtime_receipts_probe import RICH, GROUPS, OVERRIDE, fixture, run_check, version

WORKSPACE = "rich-receipt-fixture"
PATHS = {"alert": ("alert.route", "red.ini"), "info": ("info.route", "green.ini")}


def contract(group):
    required = {"source-pin", *PATHS[group]}
    if group == "alert":
        required.add(OVERRIDE)
    return CheckContract("rich-theme:" + group, "theme-check-v1", frozenset(required))


def values(root, group, env, unknown=False):
    # Bind the trusted check's baseline file recipe. A changed selector
    # invalidates reuse even if the old selected file is still present.
    known = {"source-pin": RICH.rev, **{p: version(root / p) for p in PATHS[group]}}
    if group == "alert" and not unknown:
        # A physically unset override is known, distinct from an unread key.
        known[OVERRIDE] = json.dumps(env.get(OVERRIDE))
    return known


def worker(mode, package, root, database, *, override=None, unknown=False, revoke=False):
    env = {OVERRIDE: override} if override else {}
    store = Store(database, can_read=lambda workspace, scope: workspace == WORKSPACE
                  and (scope is None or (scope == "theme-fixture" and not revoke)))
    try:
        out = []
        for group in GROUPS:
            schema = contract(group)
            inputs = values(root, group, env, unknown)
            used = mode == "recover" and reusable_pass(store, schema, WORKSPACE, inputs)
            actual = None if used else run_check(package, root, group, env)[0]
            if mode == "seed":
                if used or not actual["passed"] or set(actual["reads"]) != set(PATHS[group]):
                    raise RuntimeError("baseline scope or result differs from the trusted fixture contract")
                record_check(store, schema, WORKSPACE, event_id=f"initial-{group}",
                             scope="theme-fixture", values=inputs, passed=actual["passed"])
            out.append({"group": group, "reused": used, "passed": True if used else actual["passed"]})
        return out
    finally:
        store.close()


def child(mode, package, root, database, **kwargs):
    args = [sys.executable, "-m", "tools.persisted_receipt_probe", "--worker", mode,
            "--package", str(package), "--root", str(root), "--database", str(database)]
    for flag, value in kwargs.items():
        if value:
            args.append("--" + flag)
            if type(value) is not bool:
                args.append(value)
    res = subprocess.run(args, capture_output=True, check=True, timeout=30, text=True)
    return json.loads(res.stdout)


def run(cache):
    fixtures = (
        ("unchanged", {}, {}, set()),
        ("unrelated", {"notes.txt": "new"}, {}, set()),
        ("theme-edited", {"red.ini": "[styles]\napp = blue\n"}, {}, {"alert"}),
        ("selector-edited", {"alert.route": "blue.ini"}, {}, {"alert"}),
        ("environment-edited", {}, {"override": "blue.ini"}, {"alert"}),
        ("environment-unknown", {}, {"override": "blue.ini", "unknown": True}, {"alert"}),
        ("receipt-permission-revoked", {}, {"revoke": True}, set()),
    )
    rows = []
    with TemporaryDirectory() as tmp:
        path = Path(tmp)
        package = path / "source"
        for name, content in archive(RICH, cache).items():
            dest = package / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(content)
        base = path / "baseline"
        fixture(base, {})
        db = path / "evidence.sqlite"
        child("seed", package, base, db)
        for label, changes, flags, expected_bad in fixtures:
            folder = path / label
            fixture(folder, changes)
            measured = child("recover", package, folder, db, **flags)
            env = {OVERRIDE: flags["override"]} if flags.get("override") else {}
            truth = {g: run_check(package, folder, g, env)[0]["passed"] for g in GROUPS}
            if {g for g, passed in truth.items() if not passed} != expected_bad:
                raise RuntimeError("independent oracle disagreed with fixture")
            rows.extend({"case": label, **row, "actual_pass": truth[row["group"]]} for row in measured)
    tally = Counter()
    for row in rows:
        tally["reused" if row["reused"] else "live_checks"] += 1
        tally["stale_passes"] += bool(row["passed"] and not row["actual_pass"])
    return {"pin": RICH.rev, "distinct_reader_process_per_case": True,
            "totals": dict(tally), "cases": rows}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, default=Path(".atlas/corpus"))
    parser.add_argument("--worker", choices=("seed", "recover"))
    parser.add_argument("--package", type=Path)
    parser.add_argument("--root", type=Path)
    parser.add_argument("--database", type=Path)
    parser.add_argument("--override")
    parser.add_argument("--unknown", action="store_true")
    parser.add_argument("--revoke", action="store_true")
    args = parser.parse_args()
    if args.worker:
        output = worker(args.worker, args.package, args.root, args.database,
                        override=args.override, unknown=args.unknown, revoke=args.revoke)
    else:
        output = run(args.cache)
    print(json.dumps(output, indent=2))
