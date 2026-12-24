"""End to end: save memories under numpy 1.26, recall them after upgrading to numpy 2.1.

    python -m benchmarks.real.upgrade_demo [JOURNAL]

Builds both environments with uv, records each solution that works in the old one with
its footprint, then recalls every task in the new one and runs every solution there to
check the answer. Needs uv and access to PyPI.
"""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

TASKS = {
    "array of missing values": ["np.full(3, np.NaN)", "np.full(3, np.nan)"],
    "cast to float": ["np.array([1, 2]).astype(np.float_)", "np.array([1, 2]).astype(np.float64)"],
    "set one element": ["a = np.zeros(3)\na.itemset(0, 1.0)", "a = np.zeros(3)\na[0] = 1.0"],
    "round to 2 places": ["np.round_(1.2345, 2)"],
    "product of values": ["np.product([1, 2, 3])"],
    "swap byte order": ["np.zeros(2).newbyteorder()"],
    "common dtype": ["np.find_common_type([np.float32], [])"],
    "list to floats": ["np.asfarray([1, 2])"],
    "membership test": ["np.in1d([1, 2], [2])"],
    "integrate samples": ["np.trapz([1, 2, 3])"],
    "count unique": ["np.unique([1, 1, 2], return_counts=True)"],
    "sort complex": ["np.sort_complex([2 + 1j, 1 + 1j])"],
    "add to small ints": ["np.array([1], dtype=np.uint8) + 300"],
}
OLD, NEW, PYTHON = "1.26.4", "2.1.3", "3.11"
ROOT = Path(__file__).resolve().parents[2]


def inside(journal, mode):
    """Runs in each environment, with this repository on the path."""
    import warnings
    import numpy as np
    from atlas import Atlas, Event, Query, Workspace, footprint
    store, out = Atlas(journal), {}

    def works(code, said=None):
        try:
            with warnings.catch_warnings(record=True) as caught:
                warnings.simplefilter("always")
                exec(code, {"np": np})
            if said is not None:
                said += [f"{w.category.__name__}: {w.message}" for w in caught
                         if issubclass(w.category, (DeprecationWarning, FutureWarning))]
            return "pass"
        except Exception as error:
            return f"fail: {type(error).__name__}: {error}"[:160]

    for n, (task, codes) in enumerate(TASKS.items()):
        if mode == "learn":
            for i, code in enumerate(codes):
                said = []
                if works(code, said) == "pass":
                    used = footprint.trace([code + "\n"], {"np": np})
                    store.record(Event(f"{n}.{i}", 10 * n + i, f"run{n}.{i}", "project", task,
                                       code, "pass", "pass", {}, footprint=used,
                                       notices=said))
        else:
            got = store.recall(Query(task, task), Workspace("project", {}))
            out[task] = dict(status=got.status, action=got.action, missing=got.missing,
                             hints=got.hints,
                             truth={code: works(code) for code in codes})
    store.close()
    print(json.dumps(dict(numpy=np.__version__, tasks=out)))


def environment(folder, version):
    subprocess.run(["uv", "venv", "-q", "-p", PYTHON, str(folder)], check=True)
    subprocess.run(["uv", "pip", "install", "-q", "-p", f"{folder}/bin/python",
                    f"numpy=={version}"], check=True)
    return f"{folder}/bin/python"


def main(journal=None):
    with tempfile.TemporaryDirectory() as work:
        journal = journal or f"{work}/atlas.sqlite"
        Path(journal).unlink(missing_ok=True)
        call = f"from benchmarks.real.upgrade_demo import inside; inside({journal!r}, %r)"
        for version, mode in ((OLD, "learn"), (NEW, "recall")):
            python = environment(Path(work) / version, version)
            done = subprocess.run([python, "-c", call % mode], cwd=ROOT, capture_output=True,
                                  text=True, env={"PYTHONPATH": str(ROOT), "PATH": "/usr/bin:/bin"})
            if done.returncode:
                sys.exit(done.stderr)
        result = json.loads(done.stdout)
    score = {"right": 0, "wrong": 0}
    for task, r in result["tasks"].items():
        usable = [c for c, t in r["truth"].items() if t == "pass"]
        if r["status"] == "applicable":
            right = r["action"] in usable
        else:
            right = not usable
        score["right" if right else "wrong"] += 1
        r["verdict"] = "right" if right else "WRONG"
        print(f"{task:24} {r['status']:10} {r['verdict']:5} "
              f"{(r['action'] or '; '.join(r['missing']))[:70]!s}")
        for hint in r["hints"]:
            print(f"{'':42}hint: {hint[:110]}")
    print(json.dumps(dict(old=OLD, new=result["numpy"], **score)))
    return result


if __name__ == "__main__":
    main(*sys.argv[1:2])
