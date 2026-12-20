"""Grouped, clock-timed control selection on pinned Rich theme parsing."""
from configparser import ConfigParser
from dataclasses import dataclass
from io import StringIO
import json
from pathlib import Path
from statistics import median
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns

from tools.cross_repo_restart_pilot import archive
from tools.runtime_receipts_probe import RICH

CHANNELS = ("alert", "info")
EXPECTED = ("red", "green")
ROUTES = ("a", "b")
DOCS = ("[DEFAULT]\ntone=red\n[styles]\napp=%(tone)s\n",
        "[DEFAULT]\ntone=green\n[styles]\napp=%(tone)s\n",
        "[styles]\napp=blue\n")
CONTROLS = ("expanded", "raw", "selector")
ARMS = ("direct", "expanded", "raw", "selector", "history", "all-direct")


@dataclass(frozen=True)
class Case:
    group: str
    routes: tuple
    env: tuple
    docs: tuple
    failures: tuple


def cases():
    result = []
    for group in ("literal", "interpolation", "route", "environment"):
        for failures in ((0,), (1,), (), (0, 1)):
            routes, env, docs = list(ROUTES), [None, None], list(DOCS)
            if group in ("literal", "interpolation"):
                for i, color in enumerate(EXPECTED):
                    color = "blue" if i in failures else color
                    docs[i] = ("[styles]\napp=" + color.upper() + "\n" if group == "literal"
                               else DOCS[i].replace("tone=" + EXPECTED[i], "tone=" + color))
            else:
                for i in failures:
                    (routes if group == "route" else env)[i] = "c"
                # Harmless casing in the untouched channel, a realistic nuisance.
                for i in set(range(2)) - set(failures):
                    docs[i] = "[styles]\napp=" + EXPECTED[i].upper() + "\n"
            result.append(Case(group, tuple(routes), tuple(env), tuple(docs), failures))
    return result


def selected(case, i):
    return case.env[i] or case.routes[i]


def live(theme, case, i):
    style = theme.from_file(StringIO(case.docs["abc".index(selected(case, i))]),
                            inherit=False).styles["app"]
    return str(style) != EXPECTED[i]


def priority(case, control, i):
    route = selected(case, i)
    if control == "selector":
        return route != ROUTES[i]
    parser = ConfigParser() if control == "expanded" else ConfigParser(interpolation=None)
    parser.read_string(case.docs["abc".index(route)])
    token = parser.get("styles", "app").casefold()
    baseline = EXPECTED[i] if control == "expanded" else "%(tone)s"
    return token != baseline


def order(case, control):
    if control is None:
        return (0, 1)
    return tuple(sorted(range(2), key=lambda i: priority(case, control, i), reverse=True))


def fit(training):
    """Select a live observation from prior pairs of outcomes and controls."""
    return max(CONTROLS, key=lambda c: sum(order(case, c)[0] in truth
                                          for case, truth in training))


def dispatch(theme, case, arm, chosen, fallback):
    control = chosen if arm == "history" else arm if arm in CONTROLS else None
    first, second = order(case, control)
    hit = live(theme, case, first)
    if arm == "all-direct" or (fallback and not hit):
        return hit, live(theme, case, second) or hit, 2
    return hit, hit, 1


def score(theme, dataset, repeats=7):
    truth = []
    for case in dataset:
        outcome = tuple(i for i in range(2) if live(theme, case, i))
        if outcome != case.failures:
            raise RuntimeError(f"incorrect fixture specification: {case.group} {outcome}")
        truth.append(outcome)
    groups = sorted({case.group for case in dataset})
    train_start = perf_counter_ns()
    learned = {g: fit([(c, t) for c, t in zip(dataset, truth) if c.group != g]) for g in groups}
    fit_ms = (perf_counter_ns()-train_start)/1e6
    result = {"pin": RICH.rev, "python": sys.version.split()[0], "failing_incidents": sum(map(bool, truth)),
              "training_ms_four_folds": fit_ms, "held_out_choices": learned, "arms": {}}
    for arm in ARMS:
        rows = []
        for case in dataset:
            hits = dispatch(theme, case, arm, learned[case.group], True)
            rows.append({"group": case.group, "expected_failures": [CHANNELS[i] for i in case.failures],
                         "first_hit": hits[0], "any_hit": hits[1], "checks_with_fallback": hits[2]})
        result["arms"][arm] = {"first_hits": sum(x["first_hit"] for x in rows),
                               "fallback_hits": sum(x["any_hit"] for x in rows),
                               "checks_with_fallback": sum(x["checks_with_fallback"] for x in rows),
                               "rows": rows}
    for fallback in (False, True):
        samples = {arm: [] for arm in ARMS}
        for repeat in range(repeats):
            shift = repeat % len(ARMS)
            for arm in ARMS[shift:] + ARMS[:shift]:
                start = perf_counter_ns()
                for _ in range(4):
                    for case in dataset:
                        dispatch(theme, case, arm, learned[case.group], fallback)
                samples[arm].append((perf_counter_ns()-start)/4e6)
        for arm, times in samples.items():
            result["arms"][arm]["fallback_ms" if fallback else "first_ms"] = {
                "median": median(times), "samples": times}
    return result


def main():
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        for rel, data in archive(RICH, Path(".atlas/corpus")).items():
            dest = root / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)
        sys.path.insert(0, str(root))
        from rich.theme import Theme
        print(json.dumps(score(Theme, cases()), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
