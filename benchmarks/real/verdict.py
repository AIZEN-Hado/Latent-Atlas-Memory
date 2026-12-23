"""Score the held-out libraries against the gate in docs/REAL_CODE.md."""
import argparse
import json
from math import exp, log
from multiprocessing import Pool
from pathlib import Path
import random

import numpy as np

from benchmarks.real.audit import SPEC, SYSTEMS, audit, exposure, load, wrongly_withheld

SHARES, SEEDS, MIN_BROKEN, SMOOTH = (0., .05, .1, .2), 10, 20, .05


def one(job):
    root, library = job
    data, out = load(Path(root) / library), {}
    for name, make in SYSTEMS.items():
        for share in SHARES:
            runs = [audit(library, data, make, share, s) for s in range(SEEDS)]
            out[f"{name}@{share:g}"] = dict(
                exposure=float(np.mean([exposure(r) for r in runs])),
                wrong=float(np.mean([wrongly_withheld(r) for r in runs])))
    base = audit(library, data, SYSTEMS["random"], 0.)
    out["broken"] = sum(r["broken"] for r in base)
    out["checks"] = sum(r["archive"] for r in base)
    out["releases"] = len(base)
    out["run_seconds"] = sum(r.get("seconds", 0) for step in data[2].values() for r in step.values())
    out["probe_seconds"] = sum(e["probe_seconds"] or 0 for e in data[1])
    return library, out


def ratio(rows, ours, theirs, draws=10000):
    """Geometric mean of exposure ratios with a 95% interval over whole libraries."""
    logs = [log((r[ours]["exposure"] + SMOOTH) / (r[theirs]["exposure"] + SMOOTH)) for r in rows]
    rng = random.Random(0)
    boot = sorted(sum(rng.choices(logs, k=len(logs))) / len(logs) for _ in range(draws))
    return [round(exp(x), 3) for x in (sum(logs) / len(logs), boot[int(.025 * draws)],
                                       boot[int(.975 * draws)])]


def verdict(found):
    rows = [r for r in found.values() if r["broken"] >= MIN_BROKEN]
    rivals = ["oldest", "warned_first", "similar_to_failures"]
    out = dict(
        counted=[k for k, r in found.items() if r["broken"] >= MIN_BROKEN],
        not_counted={k: r["broken"] for k, r in found.items() if r["broken"] < MIN_BROKEN},
        zero_runs_vs_trusting=ratio(rows, "atlas@0", "random@0"),
        wrongly_withheld=round(float(np.mean([r["atlas@0"]["wrong"] for r in rows])), 3),
        zero_runs_vs_rivals_running_10={n: ratio(rows, "atlas@0", f"{n}@0.1") for n in rivals},
        vs_text_names={s: ratio(rows, f"atlas@{s}", f"text_names@{s}") for s in ("0", "0.05", "0.1")},
        notices_and_causes_add={s: ratio(rows, f"atlas@{s}", f"atlas_footprint_only@{s}")
                                for s in ("0.05", "0.1")})
    out["gate"] = {
        "1 zero runs at least halves silent breakage": out["zero_runs_vs_trusting"][2] <= .5
        and out["wrongly_withheld"] <= 1.,
        "2 zero runs beats every rival re-running 10%": all(
            v[2] < 1 for v in out["zero_runs_vs_rivals_running_10"].values()),
        "3 tracing beats a text check, both with no runs": out["vs_text_names"]["0"][2] < 1,
    }
    return out


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("root")
    cli.add_argument("--split", choices=("dev", "held_out"), default="dev")
    args = cli.parse_args()
    ready = [x for x in SPEC[args.split] if (Path(args.root) / x / "lessons.json").exists()]
    with Pool() as pool:
        found = dict(pool.imap(one, [(args.root, x) for x in ready]))
    print(json.dumps(dict(verdict(found), missing=[x for x in SPEC[args.split] if x not in ready],
                          libraries=found), indent=1))
