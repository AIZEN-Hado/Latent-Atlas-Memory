"""What can a memory do after an upgrade with no model at all?

    python -m benchmarks.agent.floor ROOT [--split dev|agent_floor]

Tasks come from real runs (benchmarks/real/harvest.py). A task is a lesson that worked in
release A, asked again in release B. It succeeds when the code used in B runs and prints
what the lesson printed in A, after normalising number formatting and numpy 2 reprs.
Half the tasks broke in B. The other half, matched to the same releases, still worked.

Policies, cheapest first:
  replay          run the remembered code
  checked         skip it when the footprint or text check says something is gone
  checked_repair  as checked. A skipped lesson is rewritten from its saved notices only.
                  One that runs and fails is rewritten from those notices and its error.
  checked_probe   as checked_repair, but a flagged lesson with no fix from its notices is
                  run anyway, to read its error and try those rewrites too
  replay_repair   run it, and on failure rewrite it from notices and error (no check)

Each rewrite is tried in the new release and must print what the lesson printed before.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import random
import re

from benchmarks.real.audit import SPEC, load

MIN_TASKS = 10
NUMBER = re.compile(r"(?<![\w.])-?(?:\d+\.\d*|\.\d+|\d+)(?:[eE][-+]?\d+)?(?![\w.])")
SCALAR = re.compile(r"\bnp\.(?:float|int|uint|complex|bool|str|bytes|longdouble|clongdouble)"
                    r"\w*\(([^()]*)\)")


def normal(text):
    text = re.sub(r" at 0x[0-9a-fA-F]+", "", text or "")
    text = SCALAR.sub(r"\1", text)
    text = re.sub(r"\bnp\.(True|False)_", r"\1", text)
    # pandas 3 defaults: microsecond datetimes and a dedicated string dtype
    text = re.sub(r"datetime64\[(?:ns|us|ms|s)\b", "datetime64[*", text)
    text = re.sub(r"dtype=['\"](?:object|str|string)['\"]|dtype: ?(?:object|str|string)\b",
                  "dtype=text", text)
    text = NUMBER.sub(lambda m: f"{float(m.group()):.6g}", text)
    text = re.sub(r"\s+", " ", text)
    return re.sub(r"\s*([\[\](),:])\s*", r"\1", text).strip()


def same(a, b):
    return normal(a) == normal(b)


def tasks(root, library):
    lessons, environments, runs = load(Path(root) / library)
    broken, working = [], {}
    for key, lesson in lessons.items():
        last = None
        for step in range(lesson["origin"], len(environments)):
            run = runs[step].get(key)
            if not run or run["outcome"] not in ("pass", "fail"):
                break
            if run["outcome"] == "pass":
                if last is not None and last[0] == step - 1:
                    working.setdefault(step, []).append((key, last[1], run))
                last = (step, run)
                continue
            if last is not None and step > lesson["origin"]:
                broken.append(dict(library=library, key=key, step=step, before=last[1], now=run,
                                   broken=True))
            break
    out = list(broken)
    for task in broken:                  # one still-working lesson from the same release
        pool = sorted(working.get(task["step"], []),
                      key=lambda w: sha256(f"{task['key']}:{w[0]}".encode()).hexdigest())
        if pool:
            key, before, run = pool[0]
            working[task["step"]].remove(pool[0])
            out.append(dict(library=library, key=key, step=task["step"], before=before, now=run,
                            broken=False))
    for task in out:
        env = environments[task["step"]]
        task["flagged"] = task["key"] in env["missing"] or task["key"] in env["text_missing"]
    return out


def outcome(task, policy):
    """(succeeded, ran broken remembered code)"""
    before, now = task["before"].get("output", ""), task["now"]
    replay_ok = now["outcome"] == "pass" and same(before, now.get("output", ""))
    def fixed(label):
        return label in now and same(before, now[label]["output"])

    stale = now["outcome"] == "fail"
    if policy == "replay":
        return replay_ok, stale
    if policy == "replay_repair":
        return replay_ok or fixed("fix_with_error"), stale
    if policy == "checked":
        return (not task["flagged"] and replay_ok), stale and not task["flagged"]
    if policy == "checked_repair":   # a flagged lesson that still works has no repair to try
        if task["flagged"]:
            return fixed("fix_from_notices"), False
        return replay_ok or fixed("fix_with_error"), stale
    if policy == "checked_probe":
        if task["flagged"] and fixed("fix_from_notices"):
            return True, False
        return replay_ok or fixed("fix_with_error"), stale
    raise KeyError(policy)


POLICIES = ("replay", "checked", "checked_repair", "checked_probe", "replay_repair")


def interval(values, draws=10000, seed=0):
    """Mean with a 95% bootstrap interval, resampling tasks within each library."""
    rng, groups = random.Random(seed), {}
    for library, value in values:
        groups.setdefault(library, []).append(value)
    total = sum(len(v) for v in groups.values())
    means = sorted(sum(sum(rng.choices(v, k=len(v))) for v in groups.values()) / total
                   for _ in range(draws))
    point = sum(sum(v) for v in groups.values()) / total
    return [round(x, 4) for x in (point, means[int(.025 * draws)], means[int(.975 * draws)])]


def score(all_tasks):
    out = {}
    for kind in (True, False):
        part = [t for t in all_tasks if t["broken"] == kind]
        label = "broken" if kind else "working"
        out[label] = dict(n=len(part), **{p: interval(
            [(t["library"], float(outcome(t, p)[0])) for t in part]) for p in POLICIES})
        out[label]["stale_runs"] = {p: interval(
            [(t["library"], float(outcome(t, p)[1])) for t in part]) for p in POLICIES}
    working = [t for t in all_tasks if not t["broken"]]
    out["harm_on_working"] = interval([(t["library"], float(outcome(t, "checked_probe")[0])
                                        - float(outcome(t, "replay")[0])) for t in working])
    broken = [t for t in all_tasks if t["broken"]]
    out["hint_available"] = interval([(t["library"], float(bool(t["before"].get("warned"))))
                                      for t in broken])
    return out


def gate(overall):
    """Fixed in docs/AGENT_TEST.md before the fresh libraries were collected."""
    broken = overall["broken"]
    return {
        "1 no model fixes at least 10% of broken memories":
            broken["checked_probe"][0] >= .10 and broken["checked_probe"][1] > .05,
        "2 no harm to memories that still work": overall["harm_on_working"][1] >= -.02,
        "3 the cautious policy runs broken code in at most 60% of broken tasks":
            broken["stale_runs"]["checked_repair"][2] <= .6,
    }


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("root")
    cli.add_argument("--split", default="dev")
    args = cli.parse_args()
    found, counted = {}, []
    for library in SPEC[args.split]:
        if (Path(args.root) / library / "lessons.json").exists():
            found[library] = tasks(args.root, library)
    for library, part in found.items():
        if sum(t["broken"] for t in part) >= MIN_TASKS:
            counted.append(library)
    report = dict(counted=counted, not_counted={k: sum(t["broken"] for t in v)
                                                for k, v in found.items() if k not in counted},
                  overall=score([t for k in counted for t in found[k]]),
                  libraries={k: score(found[k]) for k in counted})
    report["gate"] = gate(report["overall"]) if counted else {}
    print(json.dumps(report, indent=1))
