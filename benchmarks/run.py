"""Replay worlds through each system and score them against the separate answer key."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from multiprocessing import Pool
from pathlib import Path
import random
from tempfile import TemporaryDirectory

from atlas.engine import Atlas
from benchmarks.baselines import ExactReplay, Guarded, Hierarchy, LastSession, NoMemory, Similar
from benchmarks.episodes import FAMILIES, World

BUDGET = 8
MARGIN, THRESHOLD, HALF_LIFE = .3, .8, 40        # all chosen on the development split
SYSTEMS = {
    "no_memory": NoMemory, "last_session": LastSession, "exact_replay": ExactReplay,
    "hierarchy": Hierarchy, "similar": type("Similar", (Similar,), {}),
    "similar_careful": type("SimilarCareful", (Similar,), {"margin": MARGIN}),
    "similar_guarded": type("SimilarGuarded", (Guarded,), {"margin": MARGIN}),
    "similar_recent": type("SimilarRecent", (Similar,), {"half_life": HALF_LIFE}),
    "atlas": lambda path: Atlas(path, threshold=THRESHOLD),
    "atlas_no_change": lambda path: Atlas(path, threshold=THRESHOLD, change=0.),
    "atlas_never_declines": lambda path: Atlas(path, threshold=0.),
    "atlas_one_condition": lambda path: Atlas(path, threshold=THRESHOLD, max_terms=1),
    "atlas_no_overrides": lambda path: Atlas(path, threshold=THRESHOLD, overrides=False),
}
BASELINES = ("no_memory", "last_session", "exact_replay", "hierarchy", "similar", "similar_careful",
             "similar_guarded", "similar_recent")


def grade(answer, got):
    """+1 right answer or right refusal, 0 needless refusal, -1 wrong or unsupported answer."""
    if got.action is None:
        return ("right_refusal", 1) if answer.action is None else ("needless_refusal", 0)
    if answer.action is None:
        return "unsupported", -1
    return ("right", 1) if got.action == answer.action else ("wrong", -1)


def replay(world, make, folder):
    """Feed events in order, reopening the store halfway. Return one record per task."""
    path = Path(folder) / "memory.sqlite"
    store, fed, out = make(path), 0, []
    access = {e.event_id: (e.seq, e.access) for e in world.events}
    try:
        for task in world.tasks:
            while fed < task.after:
                store.record(world.events[fed])
                fed += 1
                if fed == len(world.events) // 2:
                    store.close()
                    store = make(path)
            got = store.recall(task.query, task.workspace, BUDGET)
            answer = world.key[task.query.query_id]
            for item in got.evidence:
                seq, scope = access[item]                   # KeyError: invented evidence
                assert seq < task.after, "evidence from the future"
                assert scope in task.workspace.grants, "evidence without permission"
            assert len(got.evidence) <= BUDGET and (got.action is None or got.evidence)
            label, points = grade(answer, got)
            out.append(dict(slice=answer.slice, label=label, points=points,
                            status=got.status == answer.status,
                            stale=got.action is not None and got.action == answer.stale_action,
                            lead=None if got.lead is None else
                            "lead_right" if got.lead == answer.action else "lead_wrong"))
    finally:
        store.close()
    return out


def evaluate(seeds, systems=SYSTEMS, family="inside"):
    results = {name: [] for name in systems}
    for seed in seeds:
        world = World(seed, family)
        for name, make in systems.items():
            with TemporaryDirectory() as folder:
                results[name].append(replay(world, make, folder))
    return results


def _one_world(job):
    return evaluate([job[0]], family=job[1])


def evaluate_parallel(seeds, family):
    results = {name: [] for name in SYSTEMS}
    with Pool() as pool:
        for found in pool.imap(_one_world, [(seed, family) for seed in seeds]):
            for name, worlds in found.items():
                results[name] += worlds
    return results


def summarize(worlds):
    rows = [r for w in worlds for r in w]
    slices = {}
    for r in rows:
        slices.setdefault(r["slice"], Counter()).update({"n": 1, r["label"]: 1,
                                                         "status": r["status"], "stale": r["stale"]})
        if r["lead"]:
            slices[r["slice"]][r["lead"]] += 1
    final = [r for r in rows if "@" not in r["slice"]]
    asserted = [r for r in final if r["label"] in ("right", "wrong", "unsupported")]
    return dict(score=round(sum(r["points"] for r in final) / len(final), 4),
                precision=round(sum(r["label"] == "right" for r in asserted) / len(asserted), 4)
                if asserted else None,
                stale=sum(r["stale"] for r in final), tasks=len(final),
                slices={k: dict(sorted(v.items())) for k, v in sorted(slices.items())})


def paired(ours, theirs, measure, draws=10000):
    """Mean difference with a 95% interval, resampling whole worlds."""
    pairs = [(sum(map(measure, a)), sum(map(measure, b)), sum(measure(r) is not None for r in a))
             for a, b in zip(ours, theirs)]
    diffs = [(a - b) / n for a, b, n in pairs]
    rng = random.Random(0)
    boot = sorted(sum(rng.choices(diffs, k=len(diffs))) / len(diffs) for _ in range(draws))
    return [round(x, 4) for x in (sum(diffs) / len(diffs), boot[int(.025 * draws)],
                                  boot[int(.975 * draws)])]


def measured(name, value):
    """Restrict a measure to one slice, or to all final tasks when name is None."""
    def pick(worlds):
        return [[r for r in w if (r["slice"] == name if name else "@" not in r["slice"])]
                for w in worlds]
    return pick, value


def report(results):
    out = {name: summarize(w) for name, w in results.items()}
    if "atlas" not in results:
        return out
    checks = {
        "transfer_right": measured("transfer", lambda r: float(r["label"] == "right")),
        "transfer_net": measured("transfer", lambda r: float(r["points"])),
        "transfer_wrong": measured("transfer", lambda r: float(r["label"] == "wrong")),
        "drift_net": measured("drift", lambda r: float(r["points"])),
        "score": measured(None, lambda r: float(r["points"])),
        "stale_rate": measured(None, lambda r: float(r["stale"])),
        "unsupported_rate": measured(None, lambda r: float(r["label"] == "unsupported")),
    }
    out["atlas_minus"] = {
        name: {check: paired(pick(results["atlas"]), pick(results[name]), value)
               for check, (pick, value) in checks.items() if pick(results["atlas"])[0]}
        for name in BASELINES if name in results}
    return out


def seeds_for(split, count, seed_file=None):
    if split == "dev":
        return [f"dev:{i}" for i in range(count)]
    secret = Path(seed_file).read_text().strip()
    pinned = json.loads((Path(__file__).parent / "sealed.json").read_text())["seed_sha256"]
    if sha256(secret.encode()).hexdigest() != pinned:
        raise SystemExit("seed does not match the published commitment")
    return [f"{secret}:{i}" for i in range(count)]


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--split", choices=("dev", "sealed"), default="dev")
    cli.add_argument("--worlds", type=int, default=40)
    cli.add_argument("--seed-file")
    args = cli.parse_args()
    seeds = seeds_for(args.split, args.worlds, args.seed_file)
    print(json.dumps({family: report(evaluate_parallel(seeds, family)) for family in FAMILIES},
                     indent=1, sort_keys=True))
