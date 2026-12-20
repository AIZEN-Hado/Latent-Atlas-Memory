"""Paired JSON-vs-expression-grammar comparison on fresh development cases."""
import argparse
import ast
import json
from urllib.request import ProxyHandler, Request, build_opener

from tools.model_capability_gate import BUILTINS, THRESHOLD, Task, score
from tools.restart_click_pilot import SCHEMA
from tools.restart_dry_run import encoded

ARMS = ("json", "grammar")
TASKS = (
    Task("inclusive_span", "def span(start, end):",
         "Return the number of integers in the inclusive interval, or zero if empty.",
         ("start", "end"), (((2, 5), 4), ((5, 2), 0), ((0, 0), 1), ((-4, -2), 3))),
    Task("distance_outside", "def distance(value, low, high):",
         "Return the distance from value to the closest point in [low, high]. Assume low <= high.",
         ("value", "low", "high"), (((-3, 0, 5), 3), ((9, 2, 5), 4),
                                     ((3, 0, 5), 0), ((6, 6, 6), 0))),
    Task("shorter_first", "def choose(first, second):",
         "Return the shorter string. If lengths are equal, return first.",
         ("first", "second"), ((("a", "bbb"), "a"), (("abc", "y"), "y"),
                                 (("ab", "cd"), "ab"), (("a", ""), ""))),
    Task("one_above", "def one_above(left, right, threshold):",
         "Return Boolean True exactly when one of left and right is strictly above threshold.",
         ("left", "right", "threshold"), (((4, 3, 2), False), ((5, 2, 2), True),
                                           ((2, 3, 2), True), ((-1, 0, 0), False))),
)
SYSTEM = (
    "Return only a JSON object with one expression field containing a single Python "
    "expression for the requested function. No return keyword, code fence, or statements. "
    "Use the argument names and only these builtin calls: len, min, max, int, abs. "
    "Use no string literals or float division. Use parentheses to group comparisons if needed."
)


def terminal(text):
    return json.dumps(text)


def choices(values):
    return " | ".join(map(terminal, values))


def grammar(arguments):
    """Permit a subset of Python expressions, never unrestricted Python."""
    if not all(n.isascii() and n.isidentifier() for n in arguments):
        raise ValueError("expected ASCII argument names")
    return "\n".join((
        f'root ::= {terminal(chr(123) + chr(34) + "expression" + chr(34) + ":" + chr(34))} '
        f'expr {terminal(chr(34) + chr(125))}',
        'expr ::= boolean (" if " boolean " else " expr)?',
        'boolean ::= relation ((" and " | " or ") relation)*',
        'relation ::= sum (space compare space sum)?',
        'compare ::= "<=" | ">=" | "==" | "!=" | "<" | ">"',
        'sum ::= product (space ("+" | "-") space product)*',
        'product ::= atom (space ("//" | "%") space atom)*',
        'atom ::= "-" atom | "not " atom | "(" expr ")" | value | call',
        'call ::= builtin "(" expr ("," space expr)* ")"',
        "builtin ::= " + choices(tuple(BUILTINS)),
        "value ::= " + choices((*arguments, "True", "False", *map(str, range(17)))),
        'space ::= " "?',
    ))


def request(port, model, payload, *, syntax=None):
    body = {"model": model, "messages": [
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": encoded(payload).decode()},
    ], "temperature": 0, "seed": 73, "max_tokens": 100}
    if syntax is None:
        body["response_format"] = {"type": "json_schema", "json_schema": {
            "name": "patch", "strict": True, "schema": SCHEMA}}
    else:
        body["grammar"] = syntax
    r = Request(f"http://127.0.0.1:{port}/v1/chat/completions", data=encoded(body),
                headers={"Content-Type": "application/json"})
    with build_opener(ProxyHandler({})).open(r, timeout=110) as response:
        reply = json.load(response)
    return reply["choices"][0]["message"]["content"], reply.get("usage", {})


def evaluate(content, task):
    obj = json.loads(content)
    if not isinstance(obj, dict) or set(obj) != {"expression"}:
        raise ValueError("expected only an expression field")
    expr = obj["expression"]
    # Apply the same grader, including the stated literal restriction, to both arms.
    tree = ast.parse(expr, mode="eval")
    if any(isinstance(n, ast.Constant) and isinstance(n.value, str) for n in ast.walk(tree)):
        raise ValueError("string literals are outside this comparison")
    return expr, score(expr, task)


def run(port, model):
    forced = '{"expression":"1"}'
    actual, _ = request(port, model, {"task": 'Return only {"expression":"7"}.'},
                        syntax="root ::= " + terminal(forced))
    if actual != forced:
        raise RuntimeError("server did not enforce the singleton grammar")
    rows = []
    for i, task in enumerate(TASKS):
        arms = ARMS if i % 2 == 0 else ARMS[::-1]
        payload = {"task": task.request, "code": task.signature + "\n    return ..."}
        for arm in arms:
            content, usage = request(port, model, payload,
                                     syntax=grammar(task.args) if arm == "grammar" else None)
            expr, count, status = None, 0, "valid"
            try:
                expr, count = evaluate(content, task)
            except (SyntaxError, TypeError, ValueError):
                status = "invalid"
            except ArithmeticError:
                status = "evaluation-error"
            rows.append({"task": task.name, "arm": arm, "status": status,
                         "expression": expr, "checks_passed": count,
                         "task_passed": count == len(task.examples), "usage": usage})
    summary = {}
    for arm in ARMS:
        subset = [r for r in rows if r["arm"] == arm]
        passed = sum(r["task_passed"] for r in subset)
        usable = sum(r["status"] == "valid" for r in subset)
        summary[arm] = {"usable": usable, "passed": passed, "tasks": len(subset),
                        "gate_pass": passed >= THRESHOLD and usable == len(subset)}
    return {"model": model, "singleton_control_passed": True, "summary": summary, "rows": rows}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--model", required=True)
    p.add_argument("--port", type=int, default=8176)
    args = p.parse_args()
    print(json.dumps(run(args.port, args.model), indent=2))


if __name__ == "__main__":
    main()
