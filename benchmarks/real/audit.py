"""Which memories should be re-run after a release, when only a few can be?

At each release every system keeps its own archive of lessons that passed when learned.
It may re-run a fixed share of them and must choose which. Lessons that really fail and
were not re-run stay in the archive, silently broken.
"""
import argparse
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
import random

import numpy as np

from atlas.expiry import Expiry

SPEC = json.loads((Path(__file__).parent / "libraries.json").read_text())


def load(folder):
    folder = Path(folder)
    lessons = {x["id"]: x for x in json.loads((folder / "lessons.json").read_text())}
    environments = json.loads((folder / "environments.json").read_text())
    runs = defaultdict(dict)
    for line in (folder / "runs.jsonl").read_text().splitlines():
        r = json.loads(line)
        if r["id"] in lessons:
            runs[r["step"]][r["id"]] = r
    return lessons, environments, runs


def shuffle_key(seed, key):
    return sha256(f"{seed}:{key}".encode()).digest()


class Random:
    def __init__(self, library, seed):
        self.library, self.seed, self.last, self.code = library, seed, {}, {}

    def learn(self, key, lesson, versions, run, step):
        self.last[key], self.code[key] = step, "\n".join(lesson["cells"])

    def observe(self, key, versions, run, step):
        self.last[key] = step

    def withheld(self, keys, environment):
        """Lessons to distrust without running them."""
        return set()

    def order(self, keys, versions, step):
        return sorted(keys, key=lambda k: shuffle_key(f"{self.seed}:{step}", k))


class Oldest(Random):
    """Longest since it was last seen to pass."""
    def order(self, keys, versions, step):
        return sorted(super().order(keys, versions, step), key=lambda k: self.last[k])


class WarnedFirst(Oldest):
    """Lessons whose own last pass printed a deprecation notice, then the oldest."""
    def __init__(self, library, seed):
        super().__init__(library, seed)
        self.warned = {}

    def learn(self, key, lesson, versions, run, step):
        super().learn(key, lesson, versions, run, step)
        self.warned[key] = bool(run["warned"])

    def observe(self, key, versions, run, step):
        super().observe(key, versions, run, step)
        self.warned[key] = bool(run.get("warned"))

    def order(self, keys, versions, step):
        return sorted(super().order(keys, versions, step), key=lambda k: not self.warned[k])


class DistrustWarned(WarnedFirst):
    """Withhold everything that printed a notice. Costs nothing to run."""
    def withheld(self, keys, environment):
        return {k for k in keys if self.warned[k]}


class TextNames(WarnedFirst):
    """Strong simple control: withhold if a name written in the code is gone, then warned
    first, then oldest. Needs no trace of the working run."""
    def withheld(self, keys, environment):
        return set(keys) & environment["text_missing"].keys()


class SimilarToFailures(Random):
    """Nearest in code (TF-IDF cosine) to lessons already seen to fail, minus passes."""
    def __init__(self, library, seed):
        super().__init__(library, seed)
        self.seen, self.matrix = {}, None

    def learn(self, key, lesson, versions, run, step):
        super().learn(key, lesson, versions, run, step)
        self.matrix = None

    def observe(self, key, versions, run, step):
        super().observe(key, versions, run, step)
        self.seen[key] = 1. if run["outcome"] == "fail" else -1.

    def order(self, keys, versions, step):
        if self.matrix is None:
            from sklearn.feature_extraction.text import TfidfVectorizer
            self.rows = {k: i for i, k in enumerate(self.code)}
            self.matrix = TfidfVectorizer(token_pattern=r"[A-Za-z_]\w*", lowercase=False,
                                          sublinear_tf=True).fit_transform(self.code.values())
        bad = [self.rows[k] for k, v in self.seen.items() if v > 0]
        if not bad:
            return super().order(keys, versions, step)
        good = [self.rows[k] for k, v in self.seen.items() if v < 0]
        at = [self.rows[k] for k in keys]
        near = (self.matrix[at] @ self.matrix[bad].T).max(axis=1).toarray().ravel()
        if good:
            near = near - (self.matrix[at] @ self.matrix[good].T).max(axis=1).toarray().ravel()
        ranks = {k: -x for k, x in zip(keys, near)}
        return sorted(super().order(keys, versions, step), key=ranks.get)


class Atlas(Random):
    options, footprints = {}, True

    def withheld(self, keys, environment):
        return {k for k in keys if self.engine.withhold(
            k, environment["packages"],
            [*environment["missing"].get(k, ()), *environment["text_missing"].get(k, ())]
            if self.footprints else ())}

    def __init__(self, library, seed):
        super().__init__(library, seed)
        self.engine = Expiry(**self.options)

    def learn(self, key, lesson, versions, run, step):
        super().learn(key, lesson, versions, run, step)
        self.engine.learn(key, self.library, self.code[key], versions, run["warned"])

    def observe(self, key, versions, run, step):
        super().observe(key, versions, run, step)
        self.engine.observe(key, versions, run["outcome"], cell=run.get("cell", ""),
                            message=f"{run.get('kind', '')} {run.get('error', '')}",
                            notices=run.get("warned", ()))

    def order(self, keys, versions, step):
        risk = {k: -round(self.engine.risk(k, versions), 6) for k in keys}
        return sorted(super().order(keys, versions, step), key=risk.get)


SYSTEMS = {
    "random": Random, "oldest": Oldest, "warned_first": WarnedFirst,
    "distrust_warned": DistrustWarned, "text_names": TextNames,
    "similar_to_failures": SimilarToFailures,
    "atlas": Atlas,
    "atlas_footprint_only": type("F", (Atlas,), {
        "options": {"use_causes": False, "use_notices": False}}),
    "atlas_no_footprint": type("X", (Atlas,), {"footprints": False}),
    "atlas_no_notices": type("N", (Atlas,), {"options": {"use_notices": False}}),
    "atlas_no_causes": type("C", (Atlas,), {"options": {"use_causes": False}}),
}


def audit(library, data, make, share, seed=0, batch=5):
    """Return one record per release: broken lessons in the archive, and those found."""
    lessons, environments, runs = data
    system, alive, out = make(library, seed), set(), []
    for step, environment in enumerate(environments):
        versions, now = environment["packages"], runs[step]
        pool = [k for k in sorted(alive) if now.get(k, {}).get("outcome") in ("pass", "fail")]
        broken = {k for k in pool if now[k]["outcome"] == "fail"}
        held = system.withheld(pool, environment)
        left, found, budget = [k for k in pool if k not in held], 0, round(share * len(pool))
        while budget > 0 and left:
            picks = system.order(left, versions, step)[:min(batch, budget)]
            for key in picks:
                system.observe(key, versions, now[key], step)
                if key in broken:
                    found += 1
                    alive.discard(key)
            left = [k for k in left if k not in set(picks)]
            budget -= len(picks)
        if step:
            out.append(dict(library=library, version=environment["version"], archive=len(pool),
                            broken=len(broken), found=found,
                            withheld=len(held), withheld_broken=len(held & broken),
                            retested=len(pool) - len(held) - len(left)))
        for key, lesson in lessons.items():
            if lesson["origin"] == step:
                system.learn(key, lesson, versions, now[key], step)
                alive.add(key)
    return out


def exposure(records):
    """Silently broken lessons still trusted after each audit, per 100 trusted lessons."""
    left = sum(r["broken"] - r["found"] - r["withheld_broken"] for r in records)
    kept = sum(r["archive"] - r["found"] - r["withheld"] for r in records)
    return 100 * left / kept if kept else 0.


def wrongly_withheld(records):
    """Working lessons withheld without being run, per 100 working lessons."""
    wrong = sum(r["withheld"] - r["withheld_broken"] for r in records)
    return 100 * wrong / sum(r["archive"] - r["broken"] for r in records)


def run(root, libraries, shares, seeds=20):
    out = {}
    for library in libraries:
        data = load(Path(root) / library)
        for share in shares:
            for name, make in SYSTEMS.items():
                out[library, share, name] = [audit(library, data, make, share, s)
                                             for s in range(seeds)]
    return out


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("root")
    cli.add_argument("--split", choices=("dev", "held_out"), default="dev")
    cli.add_argument("--seeds", type=int, default=5)
    args = cli.parse_args()
    shares = (0., .02, .05, .1, .2)
    libraries = [x for x in SPEC[args.split] if (Path(args.root) / x / "lessons.json").exists()]
    found = run(args.root, libraries, shares, args.seeds)
    for library in libraries:
        print(library)
        for name in SYSTEMS:
            print(f"  {name:20}", "  ".join(
                f"{share:.0%}: {np.mean([exposure(r) for r in found[library, share, name]]):5.2f}"
                f" ({np.mean([wrongly_withheld(r) for r in found[library, share, name]]):4.2f})"
                for share in shares))
