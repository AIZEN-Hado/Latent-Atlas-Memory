"""Record runtime input receipts for a pinned Rich theme check."""
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns

from tools.cross_repo_restart_pilot import FIXTURES, archive

RICH = FIXTURES[0]
GROUPS = {"alert": "red", "info": "green"}
OVERRIDE = "ATLAS_FIXTURE_ALERT_THEME"
ARMS = ("source-only", "observed-files", "observed-files+explicit-env",
        "coarse-all-inputs", "always-rerun")

# This child records reads within its controlled fixture root only. It is not
# a security sandbox and is not meant to trace arbitrary Python/native code.
CHILD = r'''
import json, os, sys
from pathlib import Path
package, fixture, group, expected = sys.argv[1:]
root = Path(fixture).resolve()
sys.path.insert(0, package)
from rich.theme import Theme
reads = set()

def audit(event, args):
    if event != "open":
        return
    name, _mode, flags = args
    if not isinstance(name, str) or flags & (os.O_WRONLY | os.O_RDWR):
        return
    path = Path(name)
    if not path.is_absolute():
        path = Path.cwd() / path
    try:
        reads.add(path.relative_to(root).as_posix())
    except ValueError:
        pass

sys.addaudithook(audit)
route = (root / (group + ".route")).read_text().strip()
override = os.environ.get("ATLAS_FIXTURE_ALERT_THEME") if group == "alert" else None
choice = override or route
if choice not in {"red.ini", "green.ini", "blue.ini"}:
    raise ValueError("unexpected fixture input")
value = str(Theme.read(str(root / choice), inherit=False).styles["app"])
print(json.dumps({"passed": value == expected, "reads": sorted(reads)}))
'''


def version(path):
    return sha256(path.read_bytes()).hexdigest() if path.is_file() else None


def snapshot(root):
    return tuple((p.name, version(p)) for p in sorted(root.iterdir()) if p.is_file())


@dataclass(frozen=True)
class Receipt:
    reads: tuple[tuple[str, str | None], ...]
    environment: tuple[str, str | None] | None
    passed: bool


def capture(root, group, environment, output):
    # Scenarios are immutable throughout each invocation; no atomicity claim.
    watched = tuple((name, version(root / name)) for name in output["reads"])
    declared = (OVERRIDE, environment.get(OVERRIDE)) if group == "alert" else None
    return Receipt(watched, declared, output["passed"])


def stale(receipt, root, environment, *, include_env):
    if any(version(root / name) != digest for name, digest in receipt.reads):
        return True
    if include_env and receipt.environment is not None:
        key, old = receipt.environment
        return old != environment.get(key)
    return False


def run_check(package, root, group, environment):
    started = perf_counter_ns()
    result = subprocess.run(
        [sys.executable, "-I", "-B", "-c", CHILD, str(package), str(root),
         group, GROUPS[group]], cwd=root, env=environment, capture_output=True,
        text=True, check=True, timeout=10)
    return json.loads(result.stdout), perf_counter_ns() - started


def fixture(root, changes):
    root.mkdir()
    data = {"alert.route": "red.ini", "info.route": "green.ini",
            "red.ini": "[styles]\napp = red\n", "green.ini": "[styles]\napp = green\n",
            "blue.ini": "[styles]\napp = blue\n", "notes.txt": "not a check input"}
    for key, content in {**data, **changes}.items():
        (root / key).write_text(content)


def run(cache, repeats):
    scenarios = (
        ("unchanged", {}, {}, set()),
        ("unrelated-file", {"notes.txt": "edited"}, {}, set()),
        ("runtime-theme-edit", {"red.ini": "[styles]\napp = blue\n"}, {}, {"alert"}),
        ("selector-change", {"alert.route": "blue.ini"}, {}, {"alert"}),
        ("unobserved-environment", {}, {OVERRIDE: "blue.ini"}, {"alert"}),
        ("unread-theme-edit", {"blue.ini": "[styles]\napp = red\n"}, {}, set()),
    )
    summary = {arm: {"stale_passes": 0, "checks_run": 0, "checks_reused": 0,
                     "time_samples_ms": []} for arm in ARMS}
    cases = []
    with TemporaryDirectory() as temp:
        path = Path(temp)
        package = path / "source"
        for relative, data in archive(RICH, cache).items():
            dest = package / relative
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)
        baseline = path / "baseline"
        fixture(baseline, {})
        receipts = {group: capture(baseline, group, {}, run_check(package, baseline, group, {})[0])
                    for group in GROUPS}
        if (not all(r.passed for r in receipts.values())
                or {p for p, _ in receipts["alert"].reads} != {"alert.route", "red.ini"}
                or {p for p, _ in receipts["info"].reads} != {"info.route", "green.ini"}):
            raise RuntimeError("unexpected baseline outcome or runtime dependencies")
        inventory = snapshot(baseline)
        roots = {}
        for label, edits, env, failures in scenarios:
            root = path / label
            fixture(root, edits)
            observed = {group: run_check(package, root, group, env)[0]["passed"] for group in GROUPS}
            if {g for g, passed in observed.items() if not passed} != failures:
                raise RuntimeError(f"oracle did not reproduce {label}")
            roots[label] = root, env, observed
        for repeat in range(repeats):
            rotated = ARMS[repeat % len(ARMS):] + ARMS[:repeat % len(ARMS)]
            for arm in rotated:
                started = perf_counter_ns()
                for label, (root, env, truth) in roots.items():
                    for group, receipt in receipts.items():
                        rerun = (
                            arm == "always-rerun"
                            or (arm == "coarse-all-inputs" and (inventory != snapshot(root) or bool(env)))
                            or (arm in ("observed-files", "observed-files+explicit-env")
                                and stale(receipt, root, env, include_env=arm.endswith("+explicit-env")))
                        )
                        value = run_check(package, root, group, env)[0]["passed"] if rerun else receipt.passed
                        # Do not conflate repeat timing passes with independent cases.
                        if repeat == 0:
                            summary[arm]["checks_run" if rerun else "checks_reused"] += 1
                            summary[arm]["stale_passes"] += bool(value and not truth[group])
                            cases.append({"case": label, "group": group, "arm": arm,
                                          "ran": rerun, "returned_pass": value, "actual_pass": truth[group]})
                summary[arm]["time_samples_ms"].append(round((perf_counter_ns() - started) / 1e6, 3))
    for arm in ARMS:
        summary[arm]["median_reuse_phase_ms"] = median(summary[arm]["time_samples_ms"])
    return {"pin": RICH.rev, "repeat_timings": repeats, "check_opportunities": len(GROUPS) * len(scenarios),
            "summary": summary, "cases": cases}


if __name__ == "__main__":
    print(json.dumps(run(Path(".atlas/corpus"), 5), indent=2))
