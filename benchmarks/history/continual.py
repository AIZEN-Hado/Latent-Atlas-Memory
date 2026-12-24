"""Replay a project and score fixed and learning memories, with full or leak-free descriptions.

    python -m benchmarks.history.continual HISTORIES [--split dev|held_out] [--weights FILE]

Every session after the warm-up is predicted before it is learned from, so all scores are
on unseen sessions. The learning memory takes one step on each session's real answer.
"""
import argparse
import json
from pathlib import Path
import random
import sys

from benchmarks.history.code import CodeIndex
from benchmarks.history.episodes import read, replay
from benchmarks.history.learned import FEATURES, Lexicon, Ranker, blind, candidates
from benchmarks.history.recall import (DEV, HELD_OUT, SAMPLE, WARMUP, Project, atlas,
                                       path_search, top, votes)

MODES = ("full", "blind")
START = {f: 0. for f in FEATURES} | {"bias": -2., "memory": 2., "memory_rank": 1., "path": .8,
                                      "path_rank": .4, "code": .8, "code_rank": .4,
                                      "cochange": 1., "first_neighbour": .5, "lexicon": 1.,
                                      "lexicon_rank": .5}


def run(clone, weights=None, code=None, sample=SAMPLE, seed=0):
    commits = read(clone)
    first = int(WARMUP * len(commits))
    found = [s for s, (c, _, _) in enumerate(replay(commits)) if c["session"] and s >= first]
    rng = random.Random(f"{clone.rstrip('/').rsplit('/', 1)[-1]}:{seed}")
    chosen = set(rng.sample(found, min(sample, len(found))))
    start = {m: dict((weights or {}).get(m) or weights or START) if weights and m in weights
             else dict(weights or START) for m in MODES}
    online = {m: Ranker(start[m]) for m in MODES}
    frozen = {m: Ranker(start[m]) for m in MODES}
    project, out, lexicon = Project(), [], Lexicon()
    for step, (commit, alive, renamed) in enumerate(replay(commits)):
        if commit["session"] and step >= first:
            project.sync(alive, renamed)
            full = f"{commit['subject']} {commit['body']}"
            record = dict(step=step, source=commit["source"], tests=commit["tests"], guess={})
            for mode in MODES:
                text = full if mode == "full" else blind(full, project)
                picks, pending = {}, []
                for wanted in ("source", "test"):      # predict everything, then learn
                    rows = candidates(project, text, wanted, alive, renamed, step, code,
                                      picks.get("source", ()), lexicon)
                    gold = set(commit["source"] if wanted == "source" else commit["tests"])
                    for name, model in (("learned", online[mode]), ("learned_frozen", frozen[mode])):
                        ranked = sorted(rows, key=lambda p: (-model.predict(rows[p]), p))[:5]
                        record["guess"][f"{mode}:{name}/{wanted}"] = ranked
                        if name == "learned":
                            picks[wanted] = ranked
                    pending.append([(x, p in gold) for p, x in rows.items()])
                for labelled in pending:
                    if any(y for _, y in labelled):
                        online[mode].learn(labelled)
                if step in chosen:
                    for wanted in ("source", "test"):
                        record["guess"][f"{mode}:path_search/{wanted}"] = top(
                            path_search(project, text, wanted), wanted)
                        if code is not None:
                            record["guess"][f"{mode}:code_search/{wanted}"] = top(
                                {p: v for p, v in code.score(text, wanted).items() if p in alive},
                                wanted)
                        record["guess"][f"{mode}:memory_existing/{wanted}"] = top(
                            votes(project, text, wanted, {}, alive, False), wanted)
                    a_source, a_test = atlas(project, text, alive, renamed)
                    record["guess"][f"{mode}:atlas/source"] = a_source
                    record["guess"][f"{mode}:atlas/test"] = a_test
                    record[f"{mode}:text"] = text[:300]
            if step in chosen:
                out.append(record)
        if code is not None:
            code.advance(commit["sha"])
        if commit["session"]:
            lexicon.learn(f"{commit['subject']} {commit['body']}",
                          commit["source"] + commit["tests"])
        project.learn(commit, step)
    return out, {m: online[m].w for m in MODES}


def recall_of(record, name):
    gold = record["source"] if name.endswith("/source") else record["tests"]
    return len(set(record["guess"][name]) & set(gold)) / len(gold)


def boot(groups, stat, draws=4000, seed=0):
    rng = random.Random(seed)
    values = sorted(stat([rng.choices(g, k=len(g)) for g in groups]) for _ in range(draws))
    return [round(stat(groups), 4), round(values[int(.025 * draws)], 4),
            round(values[int(.975 * draws)], 4)]


def gain(a, b):
    return lambda gs: sum(recall_of(r, a) - recall_of(r, b) for g in gs for r in g) / \
        sum(len(g) for g in gs)


def relative(a, b):
    return lambda gs: sum(recall_of(r, a) for g in gs for r in g) / max(
        1e-9, sum(recall_of(r, b) for g in gs for r in g)) - 1


def verdict(found):
    groups = list(found.values())
    has_code = all("full:code_search/source" in r["guess"] for g in groups for r in g)
    out = {
        "full_source_vs_memory": boot(groups, gain("full:learned/source", "full:memory_existing/source")),
        "blind_source_vs_memory": boot(groups, gain("blind:learned/source", "blind:memory_existing/source")),
        "blind_source_relative": boot(groups, relative("blind:learned/source", "blind:memory_existing/source")),
        "blind_source_vs_frozen": boot(groups, gain("blind:learned/source", "blind:learned_frozen/source")),
        "full_tests_vs_memory": boot(groups, gain("full:learned/test", "full:memory_existing/test")),
        "full_source_vs_fixed_atlas": boot(groups, gain("full:learned/source", "full:atlas/source")),
    }
    if has_code:
        out["full_source_vs_code_search"] = boot(groups, gain("full:learned/source", "full:code_search/source"))
        out["blind_source_vs_code_search"] = boot(groups, gain("blind:learned/source", "blind:code_search/source"))
    out["gate"] = {
        "1 full: beats code search by more than 5 points": has_code
        and out["full_source_vs_code_search"][1] > .05,
        "2 full: beats memory by more than 5 points": out["full_source_vs_memory"][1] > .05,
        "3 leak-free: beats code search and memory, at least 15% relative to memory": has_code
        and out["blind_source_vs_code_search"][1] > 0 and out["blind_source_vs_memory"][1] > 0
        and out["blind_source_relative"][1] >= .15,
        "4 leak-free: still learning from use beats the same start frozen":
            out["blind_source_vs_frozen"][1] > 0,
        "5 full: tests beat memory by more than 5 points": out["full_tests_vs_memory"][1] > .05,
    }
    return out


def summary(records):
    names = sorted({n for r in records for n in r["guess"]})
    return {n: round(sum(recall_of(r, n) for r in records if n in r["guess"]) /
                     max(1, sum(n in r["guess"] for r in records)), 4) for n in names}


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("histories")
    cli.add_argument("--split", choices=("dev", "held_out"), default="dev")
    cli.add_argument("--weights")
    report = {}
    cli.add_argument("--full", help="folder of full clones, for the code-search signal")
    cli.add_argument("--only", nargs="*")
    cli.add_argument("--save", help="folder for per-session records")
    args = cli.parse_args()
    weights = json.loads(Path(args.weights).read_text()) if args.weights else None
    for name in args.only or (DEV if args.split == "dev" else HELD_OUT):
        code = CodeIndex(f"{args.full}/{name}.git") if args.full else None
        records, learned = run(f"{args.histories}/{name}.git", weights, code)
        report[name] = dict(summary=summary(records), weights=learned)
        if args.save:
            Path(args.save).mkdir(parents=True, exist_ok=True)
            Path(args.save, f"{name}.json").write_text(json.dumps(dict(records=records,
                                                                        weights=learned)))
        print(name, json.dumps(report[name]["summary"]), file=sys.stderr, flush=True)
    print(json.dumps(report, indent=1))
