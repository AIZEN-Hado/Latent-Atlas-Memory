"""Runs inside each release's own environment. Standard library plus the target library."""
import doctest
from hashlib import sha256
import importlib
import io
import json
import os
import pkgutil
import re
import signal
import sys
import time
import warnings

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import footprint  # noqa: E402  (copied beside this file, so the target needs no install)
import repair  # noqa: E402

LIMIT = 8


def modules(root):
    yield root
    for info in pkgutil.walk_packages(root.__path__, root.__name__ + ".",
                                      onerror=lambda name: None):
        parts = info.name.split(".")
        if any(p.startswith("_") and p != "_libs" or p in ("tests", "conftest", "testing", "setup")
               for p in parts):
            continue
        try:
            yield importlib.import_module(info.name)
        except BaseException:
            continue


def collect(root):
    """One snippet per docstring. Examples meant to raise or be skipped are left out."""
    parser, seen = doctest.DocTestParser(), set()

    owner = root.__name__

    def visit(name, thing):
        doc = getattr(thing, "__doc__", None)
        if not isinstance(doc, str) or ">>>" not in doc:
            return
        try:
            examples = parser.get_examples(doc)
        except ValueError:
            return
        if any(doctest.SKIP in e.options for e in examples) or any(e.exc_msg for e in examples):
            return
        source = "".join(e.source for e in examples)
        if re.search(r"\b(input|open|urlopen|download|fetch_\w+|show|savefig|to_\w*file)\s*\(", source):
            return
        key = sha256(source.encode()).hexdigest()[:16]
        if len(source) > 3000 or key in seen:
            return
        seen.add(key)
        print(json.dumps(dict(id=key, name=name, home=owner, cells=[e.source for e in examples])))

    done = set()
    for module in modules(root):
        for attr, thing in sorted(vars(module).items(), key=lambda x: x[0]):
            home = getattr(thing, "__module__", None) or ""
            if attr.startswith("_") or id(thing) in done or not str(home).startswith(root.__name__):
                continue
            done.add(id(thing))
            owner = module.__name__
            visit(f"{module.__name__}.{attr}", thing)
            if isinstance(thing, type):
                for name in sorted(dir(thing)):
                    if name.startswith("_"):
                        continue
                    try:
                        member = getattr(thing, name)
                    except BaseException:
                        continue
                    visit(f"{module.__name__}.{attr}.{name}", member)


def scope(snippet, names):
    """As doctest does: the defining module's globals, then the usual short names."""
    found = {}
    try:
        found = dict(vars(importlib.import_module(snippet.get("home") or "")))
    except BaseException:
        pass
    return dict(found, **names, __name__="__main__")


def execute(snippet, names):
    """Outcome is pass if nothing raises. Printed output is kept for later comparison."""
    caught, namespace = [], scope(snippet, names)

    def keep(message, category, *_, **__):
        if issubclass(category, (DeprecationWarning, PendingDeprecationWarning, FutureWarning)):
            caught.append(f"{category.__name__}: {message}"[:400])

    warnings.showwarning = keep
    warnings.simplefilter("always")
    sys.stdout = printed = io.StringIO()
    for cell in snippet["cells"]:
        try:
            exec(compile(cell, "<lesson>", "single"), namespace)
        except BaseException as error:
            return dict(outcome="fail", kind=type(error).__name__, error=str(error)[:600],
                        cell=cell[:600], warned=sorted(set(caught))[:5])
    return dict(outcome="pass", warned=sorted(set(caught))[:5], output=printed.getvalue()[:1500])


def repaired(snippet, names):
    """Run a lesson. If it fails, try rewrites suggested first by its old notices alone,
    then by those notices plus the new error message. The first is all a memory has when it
    declines to run a flagged lesson; the second needs the failing run."""
    first = execute(snippet, names)
    if first["outcome"] == "pass":
        return first
    notices = snippet.get("notices") or []
    error = [f"{first.get('kind', '')}: {first.get('error', '')}"]
    tried = []
    for label, said in (("fix_from_notices", notices), ("fix_with_error", notices + error)):
        for cells in repair.candidates(snippet["cells"], said):
            if cells in tried:
                continue
            tried.append(cells)
            attempt = isolated(dict(snippet, cells=cells), names)
            if attempt.get("outcome") == "pass":
                first[label] = dict(cells=cells, output=attempt.get("output", ""),
                                    attempt=len(tried))
                break
        if label == "fix_from_notices" and label in first:
            first["fix_with_error"] = first[label]
            break
    first["attempts"] = len(tried)
    return first


def traced(snippet, names):
    aliases = {k: v.__name__ for k, v in names.items() if hasattr(v, "__name__")}
    try:
        text = footprint.names_in_text(snippet["cells"], aliases)
    except SyntaxError:
        text = []
    return dict(followed(snippet, names), text_names=text)


def followed(snippet, names):
    sys.stdout = io.StringIO()
    warnings.simplefilter("ignore")
    try:
        return dict(footprint=footprint.trace(snippet["cells"], scope(snippet, names)))
    except BaseException as error:
        return dict(footprint=[], untraced=f"{type(error).__name__}: {error}"[:200])


def isolated(snippet, names, action=execute):
    """A forked child, so one lesson cannot change the next."""
    read, write = os.pipe()
    child = os.fork()
    if child == 0:
        os.close(read)
        signal.signal(signal.SIGALRM, signal.SIG_DFL)
        signal.alarm(LIMIT)
        quiet = os.open(os.devnull, os.O_WRONLY)
        os.dup2(quiet, 1), os.dup2(quiet, 2)
        try:
            os.write(write, json.dumps(action(snippet, names)).encode())
        finally:
            os._exit(0)
    os.close(write)
    body = b""
    while part := os.read(read, 65536):
        body += part
    os.close(read)
    os.waitpid(child, 0)
    try:
        return json.loads(body)
    except ValueError:
        return dict(outcome="crash_or_timeout")


if __name__ == "__main__":
    request = json.load(sys.stdin)
    warnings.simplefilter("ignore")
    began = time.time()
    root = importlib.import_module(request["module"])
    if sys.argv[1] == "collect":
        collect(root)
    elif sys.argv[1] == "probe":
        found = footprint.missing(request["footprints"])
        print(json.dumps(dict(id="", missing=found, seconds=round(time.time() - began, 2))))
    else:
        names = {request["module"]: root}
        for module, alias in (("numpy", "np"), ("pandas", "pd"), ("datetime", "datetime")):
            try:
                names[alias] = importlib.import_module(module)
            except ImportError:
                pass
        if request["alias"]:
            names[request["alias"]] = root
        for alias, module in (request.get("names") or {}).items():
            try:
                names[alias] = importlib.import_module(module)
            except ImportError:
                pass
        for snippet in request["snippets"]:
            began = time.time()
            action = {"trace": traced, "run": repaired}.get(sys.argv[1], execute)
            result = isolated(snippet, names, action)
            result["seconds"] = round(time.time() - began, 3)
            print(json.dumps(dict(id=snippet["id"], **result)), flush=True)
