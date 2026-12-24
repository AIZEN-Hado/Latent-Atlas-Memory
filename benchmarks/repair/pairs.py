"""Collect real repair pairs: documentation examples that maintainers rewrote after a change.

    python -m benchmarks.repair.pairs LIBRARY OUTPUT_DIR

For each pair of consecutive releases, every documented example of the earlier release is
run there, and the example for the same object in the later release is compared. When the
two differ, the old one is also run in the later release. If it now fails and the
maintainers' new example works, that is a pair: broken code, its error and notices, and a
human-written fix. Needs uv and PyPI. Third-party code is executed, so use a sandbox.
"""
import json
import os
from pathlib import Path
import shutil
import sys

from benchmarks.real.harvest import SPEC, build, releases, work


def main(library, target):
    target = Path(target) / library
    target.mkdir(parents=True, exist_ok=True)
    base = dict(module=SPEC["import_name"].get(library, library),
                alias=SPEC["alias"].get(library), names=SPEC.get("names", {}).get(library, {}))
    previous, counts = None, {}
    folder = Path(os.environ.get("ATLAS_ENVS", "/tmp/atlas-envs")) / f"pairs-{library}"
    with (target / "pairs.jsonl").open("w") as out:
        for version, day in releases(library):
            packages = build(library, version, day, folder)
            if packages is None:
                continue
            try:
                offered = {s["name"]: s for s in work(folder, "collect", base, 900)}
                changed = [] if previous is None else [
                    old for name, old in previous["examples"].items()
                    if old["outcome"] == "pass" and name in offered
                    and offered[name]["id"] != old["id"]]
                again = [dict(old, id="old:" + old["id"]) for old in changed]
                done = {r["id"]: r for r in work(folder, "plain", dict(
                    base, snippets=[*offered.values(), *again]), 5400)}
            except Exception as error:
                print(f"skip {version}: {str(error)[-300:]}", file=sys.stderr)
                continue
            kept = 0
            for old in changed:
                then, new = done.get("old:" + old["id"], {}), done.get(offered[old["name"]]["id"], {})
                kind = (then.get("outcome"), new.get("outcome"))
                counts[kind] = counts.get(kind, 0) + 1
                if kind != ("fail", "pass"):
                    continue
                kept += 1
                out.write(json.dumps(dict(
                    library=library, name=old["name"], home=old.get("home"),
                    before=previous["version"], after=version,
                    before_packages=previous["packages"], after_packages=packages,
                    old_cells=old["cells"], old_output=old.get("output", ""),
                    notices=old.get("warned", []),
                    error=f"{then.get('kind', '')}: {then.get('error', '')}",
                    failing_cell=then.get("cell", ""),
                    new_cells=offered[old["name"]]["cells"], new_output=new.get("output", ""),
                    new_notices=new.get("warned", []))) + "\n")
            out.flush()
            examples = {name: dict(s, **{k: done.get(s["id"], {}).get(k) for k in
                                         ("outcome", "output", "warned")})
                        for name, s in offered.items()}
            print(library, version, packages["python"], f"examples {len(examples)}",
                  f"changed {len(changed)}", f"pairs {kept}", flush=True)
            previous = dict(version=version, packages=packages, examples=examples)
            shutil.rmtree(folder, ignore_errors=True)
    (target / "counts.json").write_text(json.dumps({f"{a}->{b}": n for (a, b), n in
                                                     counts.items()}, indent=1))


if __name__ == "__main__":
    main(*sys.argv[1:3])
