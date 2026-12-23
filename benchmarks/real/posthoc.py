"""Checks written after the held-out result was seen. They probe it and are not the gate."""
import json
from math import exp, log
from pathlib import Path
import sys

from benchmarks.real.audit import SPEC, load

OURS = ("File ", "already exists", "Missing optional dependency", "is not installed",
        "requires \"matplotlib", "if NumPy is not present")


def first_breaks(root, library, environmental=True):
    """Each lesson counts once, at the first release where it fails."""
    lessons, environments, runs = load(Path(root) / library)
    home = SPEC["import_name"].get(library, library)
    caught = text = broken = alarms = worked = 0
    for key, lesson in lessons.items():
        flagged = False
        for step in range(lesson["origin"] + 1, len(environments)):
            run, env = runs[step].get(key, {}), environments[step]
            flag = key in env["missing"] or key in env["text_missing"]
            if run.get("outcome") == "fail":
                absent = "No module named" in run["error"] and home not in run["error"]
                if not environmental and (absent or any(x in run["error"] for x in OURS)):
                    break
                broken += 1
                caught += flag
                text += key in env["text_missing"]
                break
            flagged |= flag and run.get("outcome") == "pass"
        else:
            worked += 1
            alarms += flagged
    return broken, caught, text, worked, alarms


if __name__ == "__main__":
    root, scores = sys.argv[1], json.loads(Path(sys.argv[2]).read_text())
    out = {}
    for label, keep in (("all_failures", True), ("without_environment_errors", False)):
        rows = {x: first_breaks(root, x, keep) for x in SPEC["held_out"]}
        total = [sum(c) for c in zip(*rows.values())]
        rest = [a - b for a, b in zip(total, rows["biopython"])]
        out[label] = dict(columns="broken, caught, caught_by_text, never_broken, false_alarms",
                          per_library=rows, total=total, without_biopython=rest)
    logs = {x: log((r["atlas@0"]["exposure"] + .05) / (r["random@0"]["exposure"] + .05))
            for x, r in scores["libraries"].items() if x in scores["counted"]}
    texts = {x: log((r["atlas@0"]["exposure"] + .05) / (r["text_names@0"]["exposure"] + .05))
             for x, r in scores["libraries"].items() if x in scores["counted"]}
    for name, part in (("vs_trusting", logs), ("vs_text_names", texts)):
        out[f"leave_one_out_{name}"] = {
            x: round(exp((sum(part.values()) - v) / (len(part) - 1)), 3) for x, v in part.items()}
    lib = scores["libraries"].values()
    out["seconds"] = dict(run_everything=round(sum(r["run_seconds"] for r in lib)),
                          look_up_footprints=round(sum(r["probe_seconds"] for r in lib), 1))
    print(json.dumps(out, indent=1))
