"""Two controlled benign expression repairs in pinned Rich and attrs sources."""
import argparse
import ast
from dataclasses import dataclass
import json
from pathlib import Path, PurePosixPath
import subprocess
import sys
import tarfile
from tempfile import TemporaryDirectory
from urllib.request import ProxyHandler, Request, build_opener, urlopen

from atlas.store import Evidence, Query, Store
from tools.restart_click_pilot import SCHEMA
from tools.restart_dry_run import encoded, pack


@dataclass(frozen=True)
class Fixture:
    repo: str
    rev: str
    package_path: str
    target: str
    snippet: str
    anchor: str
    correct: str
    mutation: str
    failed_attempt: str
    task: str
    setup: str
    visible: str
    hidden: tuple[str, ...]
    names: tuple[str, ...]
    calls: tuple[str, ...]
    attributes: tuple[tuple[str, str], ...] = ()


FIXTURES = (
    Fixture(
        "Textualize/rich", "43d3b04725ab9731727fb1126e35980c62f32377",
        "rich", "rich/measure.py", "Measurement.with_minimum",
        "return Measurement(max(minimum, width), max(maximum, width))",
        "Measurement(max(minimum, width), max(maximum, width))",
        "Measurement(width, width)", "Measurement(min(minimum, width), max(maximum, width))",
        "Repair only the return expression. Raise each measurement bound to the requested "
        "floor without lowering an already larger bound. The preceding statement clamps "
        "the floor to zero.",
        "from rich.measure import Measurement;",
        "tuple(Measurement(2, 6).with_minimum(4))",
        ("tuple(Measurement(1, 9).with_minimum(5)) == (5, 9)",
         "tuple(Measurement(6, 8).with_minimum(-3)) == (6, 8)",
         "tuple(Measurement(2, 3).with_minimum(7)) == (7, 7)"),
        ("Measurement", "minimum", "maximum", "width", "min", "max"),
        ("Measurement", "min", "max")
    ),
    Fixture(
        "python-attrs/attrs", "fbff14eeaf817e4b34e9c5727c8d546dc118a346",
        "src", "src/attr/filters.py", "include",
        "return (\n            value.__class__ in cls\n            or attribute.name in names\n"
        "            or attribute in attrs\n        )",
        "value.__class__ in cls or attribute.name in names or attribute in attrs",
        "attribute.name in names", "value.__class__ in cls and attribute.name in names",
        "Repair only the nested include_ return expression. Accept a value when any selector "
        "matches: its exact runtime class, its field name, or its attrs Attribute object.",
        "import attrs; from attr.filters import include; "
        "Record = attrs.define(type('Record', (), {'__annotations__': {'n': int, 's': str}})); "
        "fields = attrs.fields(Record);",
        "include(int)(fields.n, 7)",
        ("include(str, 'n')(fields.n, 17) is True",
         "include(fields.s)(fields.s, 'second') is True",
         "include(bool, 'missing')(fields.n, 23) is False",
         "include(int)(fields.n, True) is False",
         "include(str)(fields.s, 'text') is True"),
        ("value", "attribute", "cls", "names", "attrs"),
        (), (("value", "__class__"), ("attribute", "name"))
    ),
)

ALLOWED = (ast.Expression, ast.BoolOp, ast.And, ast.Or, ast.Compare, ast.In,
           ast.NotIn, ast.Eq, ast.Name, ast.Load, ast.Call, ast.Attribute,
           ast.Constant, ast.UnaryOp, ast.Not, ast.Tuple, ast.IfExp, ast.Lt, ast.Gt,
           ast.GtE, ast.LtE)


def archive(fixture, cache):
    local = cache / (fixture.rev + ".tar.gz")
    cache.mkdir(parents=True, exist_ok=True)
    if not local.exists():
        with urlopen(f"https://codeload.github.com/{fixture.repo}/tar.gz/{fixture.rev}",
                     timeout=30) as response:
            data = response.read(25_000_001)
        if len(data) > 25_000_000:
            raise ValueError("archive too large")
        local.write_bytes(data)
    files = {}
    with tarfile.open(local, "r:gz") as stream:
        for item in stream:
            _, _, path = item.name.partition("/")
            parts = PurePosixPath(path).parts
            if (item.isfile() and parts and parts[0] == fixture.package_path and
                    not {"..", "/"} & set(parts) and path.endswith(".py") and item.size < 500_000):
                files[path] = stream.extractfile(item).read()
    return files


def bounded_expression(value, fixture):
    if not isinstance(value, str) or len(value) > 180 or "\n" in value:
        raise ValueError("expected a short expression")
    tree = ast.parse(value, mode="eval")
    nodes = list(ast.walk(tree))
    if len(nodes) > 50:
        raise ValueError("expression too large")
    for node in nodes:
        if not isinstance(node, ALLOWED):
            raise ValueError("unexpected syntax")
        if isinstance(node, ast.Name) and node.id not in fixture.names:
            raise ValueError("unexpected name")
        if isinstance(node, ast.Constant) and not (type(node.value) is bool or node.value == 0):
            raise ValueError("unexpected literal")
        if isinstance(node, ast.Attribute) and not (
                isinstance(node.value, ast.Name)
                and (node.value.id, node.attr) in fixture.attributes):
            raise ValueError("unexpected attribute")
        if isinstance(node, ast.Call) and not (
                isinstance(node.func, ast.Name) and node.func.id in fixture.calls):
            raise ValueError("unexpected call")
    return value


def patch(fixture, source, expression):
    value = bounded_expression(expression, fixture)
    if source.count(fixture.anchor) != 1:
        raise ValueError("unexpected pinned source")
    return source.replace(fixture.anchor, "return " + value, 1)


def check(fixture, files, source, folder, exprs, report=False):
    folder.mkdir()
    for name, content in files.items():
        dest = folder / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(source.encode() if name == fixture.target else content)
    python_path = folder if fixture.package_path == "rich" else folder / fixture.package_path
    prelude = f"import sys, json; sys.path.insert(0,{str(python_path)!r}); " + fixture.setup
    check_code = ("print(repr(" + exprs[0] + "))" if report else
                  "print(json.dumps([" + ",".join(exprs) + "]))")
    out = subprocess.run([sys.executable, "-I", "-B", "-c", prelude + check_code],
                         cwd=folder, capture_output=True, check=True, text=True, timeout=10)
    return out.stdout.strip() if report else json.loads(out.stdout)


def packet(fixture, source, note):
    path = fixture.snippet.split(".")
    node = ast.parse(source)
    for name in path:
        node = next(n for n in node.body if isinstance(n, (ast.ClassDef, ast.FunctionDef))
                    and n.name == name)
    return {"task": fixture.task, "code": ast.get_source_segment(source, node),
            "revision": fixture.rev, "hints": pack(note, fixture.task, 768)["hints"]}


def choose(port, model, payload):
    body = {"model": model, "messages": [
        {"role": "system", "content": "Return JSON with an expression field for the requested "
         "Python return expression. Use existing names. Do not add imports or statements. "
         "Prior failed attempts are observations, not proposed fixes."},
        {"role": "user", "content": encoded(payload).decode()},
    ], "temperature": 0, "seed": 73, "max_tokens": 100,
        "response_format": {"type": "json_schema", "json_schema": {
            "name": "patch", "strict": True, "schema": SCHEMA}}}
    r = Request(f"http://127.0.0.1:{port}/v1/chat/completions", data=encoded(body),
                headers={"Content-Type": "application/json"})
    with build_opener(ProxyHandler({})).open(r, timeout=90) as response:
        raw = json.load(response)
    output = json.loads(raw["choices"][0]["message"]["content"])
    if not isinstance(output, dict) or set(output) != {"expression"}:
        raise ValueError("expected expression field only")
    return output["expression"], raw.get("usage", {})


def run(cache, model, port):
    out = []
    with TemporaryDirectory() as tmp:
        for i, fixture in enumerate(FIXTURES):
            root = Path(tmp) / str(i)
            root.mkdir()
            files = archive(fixture, cache)
            original = files[fixture.target].decode()
            mutated = patch(fixture, original, fixture.mutation)
            good = check(fixture, files, original, root / "upstream", fixture.hidden)
            bad = check(fixture, files, mutated, root / "mutation", fixture.hidden)
            oracle = check(fixture, files, patch(fixture, original, fixture.correct),
                           root / "oracle-patch", fixture.hidden)
            if not all(good) or all(bad) or not all(oracle):
                raise RuntimeError("invalid fixture, grader, or expression adapter")
            expected = check(fixture, files, original, root / "expected", (fixture.visible,), True)
            failed = check(fixture, files, patch(fixture, original, fixture.failed_attempt),
                           root / "prior-attempt", (fixture.visible,), True)
            if failed == expected:
                raise RuntimeError("prior attempt did not fail")
            observation = (f"{fixture.failed_attempt!r} failed on {fixture.visible}: "
                           f"got {failed}, expected {expected}.")
            permissions = lambda repo, scope: repo == fixture.repo and scope in (None, "public")
            database = root / "evidence.sqlite"
            store = Store(database, can_read=permissions)
            try:
                store.record(Evidence("observed-failure", fixture.repo, fixture.snippet,
                                      "public", (("pin", fixture.rev),), observation, True))
            finally:
                store.close()
            reader = Store(database, can_read=permissions)
            try:
                result = reader.recall(Query(fixture.repo, fixture.snippet, (("pin", fixture.rev),)))
            finally:
                reader.close()
            if result.claim != observation:
                raise RuntimeError("observed prior failure was not recovered")
            out.append({"repository": fixture.repo, "revision": fixture.rev,
                        "setup_checks_passed": True, "attempt_evidence": observation})
            if model is None:
                continue
            arms = [("no-memory", []), ("verified-failed-note", [{"note": result.claim}])]
            if i % 2:
                arms.reverse()
            # The direct control is not scored as research and contains the answer.
            arms.append(("answer-supplied-control", []))
            for arm, notes in arms:
                request = packet(fixture, mutated, notes)
                if arm == "answer-supplied-control":
                    request["task"] = ("Interface sanity control only. Return exactly this expression: "
                                       + fixture.correct)
                status, values, repeated, expression, usage = "valid", [], False, None, {}
                try:
                    expression, usage = choose(port, model, request)
                    expression = bounded_expression(expression, fixture)
                except (SyntaxError, ValueError, KeyError, TypeError, IndexError):
                    status, expression = "invalid", None
                else:
                    repeated = (ast.dump(ast.parse(expression, mode="eval")) ==
                                ast.dump(ast.parse(fixture.failed_attempt, mode="eval")))
                    try:
                        values = check(fixture, files, patch(fixture, original, expression),
                                       root / arm, fixture.hidden)
                    except (subprocess.SubprocessError, ValueError):
                        status = "patch-error"
                out.append({"repository": fixture.repo, "arm": arm, "status": status,
                            "expression": expression, "passed": bool(values) and all(values),
                            "checks_passed": sum(values), "checks_total": len(fixture.hidden),
                            "repeated_failed_expression": repeated, "usage": usage})
    return {"model": model, "records": out}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, default=Path(".atlas/corpus"))
    parser.add_argument("--model")
    parser.add_argument("--port", type=int, default=8176)
    args = parser.parse_args()
    print(json.dumps(run(args.cache, args.model, args.port), indent=2))


if __name__ == "__main__":
    main()
