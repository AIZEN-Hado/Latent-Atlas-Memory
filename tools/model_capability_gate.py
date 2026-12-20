"""Out-of-pilot development gate for the constrained repair interface."""
import argparse
import ast
from dataclasses import dataclass
import json

from tools.cross_repo_restart_pilot import choose

THRESHOLD = 3


@dataclass(frozen=True)
class Task:
    name: str
    signature: str
    request: str
    args: tuple[str, ...]
    examples: tuple[tuple[tuple, object], ...]


TASKS = (
    Task("ceiling_groups", "def groups(n, size):",
         "For nonnegative n and positive size, return the smallest integer number of groups "
         "of capacity size that can hold n items. No floating point.",
         ("n", "size"), (((0, 4), 0), ((9, 4), 3), ((8, 4), 2), ((1, 50), 1))),
    Task("clamp", "def clamp(value, lower, upper):",
         "Return value clipped to the inclusive range [lower, upper]. Assume lower <= upper.",
         ("value", "lower", "upper"), (((-4, 0, 3), 0), ((9, 0, 3), 3),
                                       ((2, 0, 3), 2), ((6, 5, 5), 5))),
    Task("sign", "def sign(value):",
         "Return -1 for negative values, 0 for zero, and 1 for positives.",
         ("value",), (((-10,), -1), ((0,), 0), ((10,), 1), ((1,), 1))),
    Task("label_prefix", "def label(text, prefix):",
         "Attach prefix directly before nonempty text. Return the empty string unchanged.",
         ("text", "prefix"), ((("", "P:"), ""), (("ok", "P:"), "P:ok"),
                               (("x", ""), "x"), ((" a ", "#"), "# a "))),
)
BUILTINS = {"len": len, "min": min, "max": max, "int": int, "abs": abs}
ALLOWED = (ast.Expression, ast.IfExp, ast.BinOp, ast.Add, ast.Sub, ast.FloorDiv,
           ast.Mod, ast.UnaryOp, ast.USub, ast.UAdd, ast.Not, ast.Compare, ast.Lt,
           ast.LtE, ast.Gt, ast.GtE, ast.Eq, ast.NotEq, ast.Name, ast.Load, ast.Call,
           ast.Constant, ast.BoolOp, ast.And, ast.Or)


def compiled(proposal, task):
    if not isinstance(proposal, str) or len(proposal) > 140 or "\n" in proposal:
        raise ValueError("invalid expression length")
    tree = ast.parse(proposal, mode="eval")
    nodes = list(ast.walk(tree))
    if len(nodes) > 60:
        raise ValueError("too many syntax nodes")
    for node in nodes:
        if not isinstance(node, ALLOWED):
            raise ValueError("unsupported syntax")
        if isinstance(node, ast.Name) and node.id not in (*task.args, *BUILTINS):
            raise ValueError("unexpected name")
        if isinstance(node, ast.Call) and not (isinstance(node.func, ast.Name)
                                               and node.func.id in BUILTINS):
            raise ValueError("unexpected call")
        if isinstance(node, ast.Constant):
            value = node.value
            if not ((type(value) is int and abs(value) <= 16)
                    or (isinstance(value, str) and len(value) <= 12)):
                raise ValueError("unexpected literal")
    return compile(tree, "<capability gate>", "eval")


def score(proposal, task):
    code = compiled(proposal, task)
    return sum(
        type(actual) is type(expected) and actual == expected
        for args, expected in task.examples
        for actual in [eval(code, {"__builtins__": BUILTINS}, dict(zip(task.args, args)))]
    )


def gate(port, model):
    rows = []
    for task in TASKS:
        payload = {"task": task.request, "code": task.signature + "\n    return ...", "hints": []}
        proposal, usage, count, status = None, {}, 0, "valid"
        try:
            proposal, usage = choose(port, model, payload)
            count = score(proposal, task)
        except (SyntaxError, ValueError, KeyError, IndexError, NameError):
            status = "invalid-expression"
        except (TypeError, ArithmeticError):
            status = "evaluation-error"
        rows.append({"task": task.name, "status": status,
                     "proposal": proposal if status == "valid" else None,
                     "unit_checks_passed": count, "unit_checks_total": len(task.examples),
                     "task_passed": count == len(task.examples), "usage": usage})
    task_passes = sum(r["task_passed"] for r in rows)
    gate_pass = task_passes >= THRESHOLD and all(r["status"] == "valid" for r in rows)
    return {"model": model, "threshold": THRESHOLD, "tasks_passed": task_passes,
            "task_count": len(rows), "gate_pass": gate_pass, "trials": rows}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--port", type=int, default=8176)
    p.add_argument("--model", required=True)
    args = p.parse_args()
    print(json.dumps(gate(args.port, args.model), indent=2))


if __name__ == "__main__":
    main()
