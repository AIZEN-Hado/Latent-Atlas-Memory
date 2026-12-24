"""Which past tasks belong in a short briefing for a new one?

    python -m benchmarks.history.lessons HISTORIES RECORDS [NAME ...] [--polyglot]

Three past tasks are recalled for each scored session. One is relevant when it changed a
source file that the new task really changes. "words" ranks by similar description alone.
"files" adds the overlap between the past task's files and the files the learning memory
predicted for the new task (RECORDS, saved by continual.py), which the agent also has.
"""
import argparse
import json
from pathlib import Path
import random

from benchmarks.history.episodes import read, replay

POOL, SHOWN = 30, 3
WEIGHTS = (0., .25, .5, 1., 2., 4.)


def rank(found, docs, predicted, follow_to, weight):
    best = found[0][1] if found else 1
    place = {p: 1 / (1 + i) for i, p in enumerate(predicted)}

    def score(item):
        i, sim = item
        shared = max((place.get(follow_to(p), 0.) for p in docs[i][0]), default=0.)
        return sim / best + weight * shared
    return [i for i, _ in sorted(found, key=lambda x: (-score(x), -x[0]))[:SHOWN]]


def run(clone, records):
    from benchmarks.history.learned import blind
    from benchmarks.history.recall import Project, follow
    wanted = {r["step"]: r for r in records}
    project, out = Project(), []
    for step, (commit, alive, renamed) in enumerate(replay(read(clone))):
        if not commit["session"]:
            continue
        if step in wanted:
            project.sync(alive, renamed)
            full = f"{commit['subject']} {commit['body']}"
            gold, row = set(commit["source"]), {}
            docs = project.memory.docs
            for mode, text in (("full", full), ("blind", blind(full, project))):
                found = project.memory.similar(text, POOL)
                predicted = wanted[step]["guess"][f"{mode}:learned/source"]
                for w in WEIGHTS:
                    picks = rank(found, docs, predicted, lambda p: follow(p, renamed, alive), w)
                    good = sum(any(follow(p, renamed, alive) in gold for p in docs[i][0])
                               for i in picks)
                    row[f"{mode}:{w:g}"] = (good / SHOWN, float(good > 0))
            out.append(row)
        project.learn(commit, step)
    return out


def interval(groups, a, b, part, draws=4000):
    rng = random.Random(0)

    def stat(gs):
        return sum(r[a][part] - r[b][part] for g in gs for r in g) / sum(map(len, gs))
    values = sorted(stat([rng.choices(g, k=len(g)) for g in groups]) for _ in range(draws))
    return [round(x, 4) for x in (stat(groups), values[int(.025 * draws)], values[int(.975 * draws)])]


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("histories")
    cli.add_argument("records")
    cli.add_argument("names", nargs="+")
    cli.add_argument("--polyglot", action="store_true")
    cli.add_argument("--weight", default="1")
    args = cli.parse_args()
    if args.polyglot:
        from benchmarks.history.polyglot import install
        install()
    groups = [run(f"{args.histories}/{n}.git", json.loads(
        Path(args.records, f"{n}.json").read_text())["records"]) for n in args.names]
    rows = [r for g in groups for r in g]
    report = dict(sessions=len(rows), relevant_share_and_any={
        k: [round(sum(r[k][i] for r in rows) / len(rows), 4) for i in (0, 1)] for k in rows[0]})
    for mode in ("full", "blind"):
        report[f"{mode}_gain"] = dict(zip(("share", "any"), (
            interval(groups, f"{mode}:{args.weight}", f"{mode}:0", i) for i in (0, 1))))
    report["per_project_share"] = {n: {f"{m}:{w}": round(sum(r[f"{m}:{w}"][0] for r in g) / len(g), 3)
                                       for m in ("full", "blind") for w in ("0", args.weight)}
                                   for n, g in zip(args.names, groups)}
    print(json.dumps(report, indent=1))
