"""One-action transfer: learn from pinned Click, validate in other resolvers."""
import argparse
from collections import ChainMap
from configparser import ConfigParser
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from atlas.precedence_state import PrecedenceState
from tools.restart_click_pilot import REV, source_archive

ROLES = ("explicit", "ambient", "default")
COMMON = "ordinary"
PAIRS = (("explicit", "ambient"), ("ambient", "default"))
TARGETS = (("explicit", "default"), ROLES, ("explicit", "ambient"),
           ("ambient", "default"))


def click_resolve(click, values):
    option = click.Option(["--tone"], default=values.get("default"),
                          envvar="ATLAS_TRANSFER_FIXTURE")
    option.resolve_envvar_value = lambda _ctx: values.get("ambient")
    command = click.Command("run", params=[option])
    args = ["--tone", values["explicit"]] if "explicit" in values else []
    ctx = command.make_context("run", args, resilient_parsing=False)
    with ctx:
        return ctx.params["tone"]


def ini(values):
    parser = ConfigParser()
    parser.read_dict({"DEFAULT": {"tone": values["default"]} if "default" in values else {},
                      "panel": {"tone": values["ambient"]} if "ambient" in values else {}})
    return parser.get("panel", "tone",
                      vars={"tone": values["explicit"]} if "explicit" in values else None)


def layered(values, order):
    return ChainMap(*({"tone": values[i]} for i in order if i in values))["tone"]


def replay(scope, active, observations):
    """Strong archive baseline: traverse raw relations on each query."""
    if not any(s == scope for s, _, _ in observations):
        return None
    edges = {i: {b for s, a, b in observations if s == scope and a == i} for i in ROLES}

    def reachable(i):
        seen, pending = set(), list(edges[i])
        while pending:
            k = pending.pop()
            if k not in seen:
                seen.add(k)
                pending.extend(edges[k] - seen)
        return seen

    closure = {i: reachable(i) for i in ROLES}
    if any(i in seen for i, seen in closure.items()):
        return None
    found = [i for i in active if set(active)-{i} <= closure[i]]
    return found[0] if len(found) == 1 else None


def evaluate(click):
    evidence = []
    for pair in PAIRS:
        observed = click_resolve(click, {r: r for r in pair})
        if observed not in pair:
            raise RuntimeError("Click did not resolve one of the injected inputs")
        evidence.append((COMMON, observed, next(r for r in pair if r != observed)))
    state = PrecedenceState.compile(COMMON, ROLES, evidence)
    results = []
    for mode, resolver, scope in (
            ("ConfigParser", ini, COMMON),
            ("ChainMap ordinary", lambda v: layered(v, ROLES), COMMON),
            ("ChainMap visible override", lambda v: layered(v, ROLES[::-1]), "local"),
            ("ChainMap invisible override", lambda v: layered(v, ROLES[::-1]), COMMON)):
        for active in TARGETS:
            values = dict.fromkeys(active, "same")
            if resolver(values) != "same":
                raise RuntimeError("fixture is not initially ambiguous")
            direct = next((a for s, a, b in evidence if s == scope and {a, b} == set(active)), None)
            policies = {"fixed-forward": next(r for r in ROLES if r in active),
                        "exact-record": direct,
                        "archive-replay": replay(scope, active, evidence),
                        "compiled-state": state.winner(scope, active)}
            rows = {}
            for name, action in policies.items():
                rows[name] = {"action": action, "success": None if action is None else
                              resolver({**values, action: "changed"}) == "changed"}
            results.append({"mode": mode, "active": active, "policies": rows})
    return {"click_commit": REV, "python": sys.version.split()[0], "evidence": evidence,
            "state_rows": state.reach, "cases": results}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cache", type=Path, default=Path(".atlas/corpus"))
    args = p.parse_args()
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        for rel, contents in source_archive(args.cache).items():
            dest = root / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(contents)
        sys.path.insert(0, str(root / "src"))
        import click
        print(json.dumps(evaluate(click), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
