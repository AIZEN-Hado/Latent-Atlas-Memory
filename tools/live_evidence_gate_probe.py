"""Current evidence versus historical priority on the restartable Rich loop."""
import argparse
from configparser import ConfigParser, Error as ConfigError
from dataclasses import asdict
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from atlas.check_loop import CheckJob, run_batch
from atlas.store import Store
from atlas.transition_memory import TransitionMemory
from tools.check_loop_restart_probe import FEATURES, ORDER, PREDICTION_CONTEXT, WORKSPACE, invoke
from tools.cross_repo_restart_pilot import archive
from tools.persisted_receipt_probe import contract, values
from tools.runtime_receipts_probe import OVERRIDE, RICH, fixture, run_check

ARMS = ("fixed", "history-only", "current-only", "current+history")
BASE = "[DEFAULT]\ntone = green\n[styles]\napp = %(tone)s\n"


def preview(root, group, env, unknown=False):
    """Return a raw style token; intentionally not the behavioral checker."""
    if group == "alert" and unknown:
        return None
    try:
        route = (root / (group + ".route")).read_text().strip()
        route = (env.get(OVERRIDE) or route) if group == "alert" else route
        if route not in {"red.ini", "green.ini", "blue.ini"}:
            return None
        config = ConfigParser(interpolation=None)
        config.read_string((root / route).read_text())
        return route, config.get("styles", "app")
    except (OSError, UnicodeError, ConfigError):
        return None


def signal(baseline, root, group, env, unknown):
    a, b = preview(baseline, group, {}), preview(root, group, env, unknown)
    return "unknown" if a is None or b is None else "modified" if a != b else "unchanged"


def recover(arm, store, package, root, baseline, override, unknown):
    env = {OVERRIDE: override} if override else {}
    current = arm in ("current-only", "current+history")
    historical = arm in ("history-only", "current+history")
    state = TransitionMemory(PREDICTION_CONTEXT)
    if historical:
        for group in ORDER:
            note = store.history("training:" + group)
            if (note and note.verified and note.workspace == WORKSPACE
                    and note.topic == "verified-fixture-outcome"
                    and ("prediction-context", PREDICTION_CONTEXT) in note.inputs
                    and ("group", group) in note.inputs and note.claim in {"0", "1"}):
                state.observe(PREDICTION_CONTEXT, FEATURES[group], int(note.claim))
    hints = {g: signal(baseline, root, g, env, unknown) for g in ORDER} if current else {}

    def priority(group):
        return ({"modified": 2, "unknown": 1, "unchanged": 0}[hints[group]],
                state.predict(PREDICTION_CONTEXT, FEATURES[group]) or 0)
    order = sorted(ORDER, key=priority, reverse=True) if current else ORDER
    jobs = [CheckJob(g, FEATURES[g], 2, contract(g),
                     lambda g=g: values(root, g, env, unknown),
                     lambda g=g: run_check(package, root, g, env)[0]["passed"],
                     True) for g in order]
    result = run_batch(store, WORKSPACE, "receipt-fixture", jobs, budget=3-int(current),
                       context=PREDICTION_CONTEXT, state=state if arm == "history-only" else None)
    return {**asdict(result), "cost": result.spent + int(current), "hints": hints}


def child(arm, package, baseline, root, db, *flags):
    r = subprocess.run([sys.executable, "-m", "tools.live_evidence_gate_probe", "--worker", arm,
                        "--package", str(package), "--baseline", str(baseline),
                        "--root", str(root), "--database", str(db), *map(str, flags)],
                       capture_output=True, timeout=30, text=True)
    if r.returncode:
        raise RuntimeError(f"worker {arm} failed: {r.stderr.strip()}")
    return json.loads(r.stdout)


def run():
    scenarios = (
        ("unchanged", {}, {}, set()),
        ("alert-regime", {"red.ini": "[styles]\napp = blue\n",
                          "green.ini": BASE + "# cosmetic\n"}, {}, {"alert"}),
        ("info-regime", {"red.ini": "[styles]\napp=red\n",
                         "green.ini": "[styles]\napp = blue\n"}, {}, {"info"}),
        ("ambiguous-info-fails", {"red.ini": "[styles]\napp = RED\n",
                                  "green.ini": "[styles]\napp = blue\n"}, {}, {"info"}),
        ("ambiguous-alert-fails", {"red.ini": "[styles]\napp = blue\n",
                                   "green.ini": "[styles]\napp = GREEN\n"}, {}, {"alert"}),
        ("misleading-preview", {"red.ini": "[styles]\napp = RED\n",
                                "green.ini": BASE.replace("tone = green", "tone = blue")}, {}, {"info"}),
        ("unknown-override", {}, {OVERRIDE: "blue.ini"}, {"alert"}),
    )
    out = []
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        package = root / "source"
        for rel, data in archive(RICH, Path(".atlas/corpus")).items():
            dest = package / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)
        baseline, example = root / "baseline", root / "earlier"
        fixture(baseline, {"green.ini": BASE})
        fixture(example, {"green.ini": BASE, "red.ini": "[styles]\napp = blue\n"})
        initial = root / "seed.sqlite"
        child("seed", package, baseline, baseline, initial, "--example", example)
        for name, changes, env, expected in scenarios:
            current = root / name
            fixture(current, {"green.ini": BASE, **changes})
            truth = {g: run_check(package, current, g, env)[0]["passed"] for g in ORDER}
            if {g for g, ok in truth.items() if not ok} != expected:
                raise RuntimeError("independent behavior checks did not establish " + name)
            for arm in ARMS:
                db = root / f"{name}-{arm}.sqlite"
                db.write_bytes(initial.read_bytes())
                flags = ("--override", env[OVERRIDE], "--unknown") if env else ()
                result = child(arm, package, baseline, current, db, *flags)
                actions = {r["job"]: r["status"] for r in result["results"]}
                out.append({"case": name, "policy": arm, **result,
                            "detected": sum(s == "live-fail" and not truth[g] for g, s in actions.items()),
                            "stale_passes": sum(s in ("live-pass", "verified-cache-pass") and not truth[g]
                                                for g, s in actions.items())})
    return {"source": RICH.rev, "budget_units": 3, "trials": out}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--worker", choices=("seed", *ARMS))
    for key in ("package", "baseline", "root", "database", "example"):
        p.add_argument("--" + key, type=Path)
    p.add_argument("--override")
    p.add_argument("--unknown", action="store_true")
    a = p.parse_args()
    if a.worker:
        s = Store(a.database, can_read=lambda w, scope: w == WORKSPACE
                  and scope in (None, "training-fixture", "receipt-fixture"))
        try:
            result = invoke("seed", s, a.baseline, a.package, example=a.example) if a.worker == "seed" \
                     else recover(a.worker, s, a.package, a.root, a.baseline, a.override, a.unknown)
        finally:
            s.close()
    else:
        result = run()
    print(json.dumps(result, indent=2))
