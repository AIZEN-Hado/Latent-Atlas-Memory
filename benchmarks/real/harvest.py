"""Run a library's own documentation examples across its real releases.

    python -m benchmarks.real.harvest LIBRARY OUTPUT_DIR

Each example that runs without error in the release that documented it becomes a
lesson. Every later release then runs it for real. One JSON line is written per run.
Needs `uv` and network access to PyPI. Third-party code is executed, so use a sandbox.
"""
from datetime import date, datetime, timedelta
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from urllib.request import urlopen

SPEC = json.loads((Path(__file__).parent / "libraries.json").read_text())
HERE = Path(__file__).parent
RELEASES, LESSONS, START = 10, 900, date(2019, 9, 1)
PYTHONS = [("3.8", date(2019, 10, 14)), ("3.9", date(2020, 10, 5)), ("3.10", date(2021, 10, 4)),
           ("3.11", date(2022, 10, 24)), ("3.12", date(2023, 10, 2)), ("3.13", date(2024, 10, 7))]


def releases(library):
    """The last patch of each minor release since START, thinned evenly to RELEASES."""
    with urlopen(f"https://pypi.org/pypi/{library}/json", timeout=60) as r:
        found = json.load(r)["releases"]
    minors = {}
    for version, files in found.items():
        wheels = [f for f in files if f["packagetype"] == "bdist_wheel" and not f["yanked"]]
        if not re.fullmatch(r"\d+(\.\d+)+", version) or not wheels:
            continue
        number = tuple(map(int, version.split(".")))
        day = datetime.fromisoformat(wheels[0]["upload_time"]).date()
        minors.setdefault(number[:2], []).append((number, version, day))
    last = sorted(max(v) for v in minors.values())
    last = [(v, d) for _, v, d in last if d >= START]
    last.sort(key=lambda x: x[1])
    if len(last) > RELEASES:
        last = [last[round(i * (len(last) - 1) / (RELEASES - 1))] for i in range(RELEASES)]
    return last


def build(library, version, day, folder):
    """An environment as it would have been resolved a month after the release."""
    usable = [p for p, out in PYTHONS if out + timedelta(days=240) <= day] or ["3.8"]
    extras = SPEC["extras"].get(library, [])
    wanted = [f"{library}=={version}", *extras]
    for python in reversed(usable):
        shutil.rmtree(folder, ignore_errors=True)
        made = subprocess.run(["uv", "venv", "-q", "-p", python, str(folder)], capture_output=True)
        got = subprocess.run(["uv", "pip", "install", "-q", "-p", f"{folder}/bin/python",
                              "--only-binary", ":all:", "--exclude-newer",
                              str(day + timedelta(days=30)), *wanted],
                             capture_output=True, text=True)
        if made.returncode == 0 and got.returncode == 0:
            listed = subprocess.run(["uv", "pip", "list", "-p", f"{folder}/bin/python", "--format",
                                     "json"], capture_output=True, text=True, check=True)
            return {"python": python, **{p["name"].lower(): p["version"]
                                         for p in json.loads(listed.stdout)}}
    print(f"skip {version}: {got.stderr.strip()[-300:]}", file=sys.stderr)
    return None


def work(folder, mode, request, timeout):
    env = {"PATH": f"{folder}/bin:/usr/bin:/bin", "HOME": "/tmp", "MPLBACKEND": "Agg",
           "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "POLARS_MAX_THREADS": "1",
           "PYTHONHASHSEED": "0", "LANG": "C.UTF-8"}
    for source in (HERE / "worker.py", HERE.parents[1] / "atlas" / "footprint.py",
                   HERE.parents[1] / "atlas" / "repair.py"):
        shutil.copy(source, folder)
    out = subprocess.run([f"{folder}/bin/python", f"{folder}/worker.py", mode], input=json.dumps(request),
                         capture_output=True, text=True, env=env, timeout=timeout, cwd="/tmp")
    if out.returncode:
        raise RuntimeError(out.stderr[-800:])
    return [json.loads(line) for line in out.stdout.splitlines() if line.startswith('{"id"')]


def main(library, target):
    target = Path(target) / library
    target.mkdir(parents=True, exist_ok=True)
    name = SPEC["import_name"].get(library, library)
    base = dict(module=name, alias=SPEC["alias"].get(library),
                names=SPEC.get("names", {}).get(library, {}))
    lessons, environments, said = {}, [], {}
    with (target / "runs.jsonl").open("w") as runs:
        for version, day in releases(library):
            folder = Path(os.environ.get("ATLAS_ENVS", "/tmp/atlas-envs")) / library
            packages = build(library, version, day, folder)
            if packages is None:
                continue
            try:
                offered = work(folder, "collect", base, 900)
                step = len(environments)
                fresh = [s for s in offered if s["id"] not in lessons]
                # A fixed share of slots per release, chosen by hash, so no release dominates.
                fresh.sort(key=lambda s: sha256(s["id"].encode()).hexdigest())
                room = LESSONS // 2 if step == 0 else LESSONS // (2 * (RELEASES - 1))
                fresh = {s["id"]: s for s in fresh[:room]}
                old = [dict(s, notices=said.get(k, [])) for k, s in lessons.items()]
                done = work(folder, "run", dict(base, snippets=[*old, *fresh.values()]), 5400)
            except (RuntimeError, subprocess.TimeoutExpired) as error:
                print(f"skip {version}: {str(error)[-300:]}", file=sys.stderr)
                continue
            probe, text = [work(folder, "probe", dict(base, footprints={
                k: s[kind] for k, s in lessons.items()}), 600)[0] if lessons else {}
                for kind in ("footprint", "text_names")]
            environments.append(dict(step=step, version=version, date=str(day), packages=packages,
                                     missing=probe.get("missing", {}),
                                     text_missing=text.get("missing", {}),
                                     probe_seconds=probe.get("seconds")))
            count = {}
            for r in done:
                known = r["id"] in lessons
                count[known, r["outcome"]] = count.get((known, r["outcome"]), 0) + 1
                if not known:
                    if r["outcome"] != "pass":
                        continue
                    lessons[r["id"]] = dict(fresh[r["id"]], origin=step)
                if r["outcome"] == "pass":
                    said[r["id"]] = r.get("warned", [])
                runs.write(json.dumps(dict(r, step=step)) + "\n")
            runs.flush()
            new = [s for s in lessons.values() if s["origin"] == step]
            for r in work(folder, "trace", dict(base, snippets=new), 3600):
                lessons[r["id"]].update(footprint=r.get("footprint", []),
                                        text_names=r.get("text_names", []), untraced=r.get("untraced"))
            for lesson in new:
                lesson.setdefault("footprint", [])
                lesson.setdefault("text_names", [])
            print(library, version, packages["python"], day, "old lessons:",
                  {k[1]: v for k, v in count.items() if k[0]}, "new:",
                  {k[1]: v for k, v in count.items() if not k[0]},
                  "probe flags:", len(probe.get("missing", {})), "in", probe.get("seconds"),
                  "s; untraced:", sum(bool(s.get("untraced")) for s in new), flush=True)
            shutil.rmtree(folder, ignore_errors=True)
    (target / "lessons.json").write_text(json.dumps(list(lessons.values())))
    (target / "environments.json").write_text(json.dumps(environments, indent=1))


if __name__ == "__main__":
    main(*sys.argv[1:3])
