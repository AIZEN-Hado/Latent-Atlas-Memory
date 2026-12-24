"""What a working solution relied on, and whether a new environment still offers it.

trace() replays code that is known to work and records every third-party attribute,
import and call shape it used. missing() looks those up in the current environment
without running the code. Names and arguments only: changed behavior is not visible here.

Standard library only, and valid on Python 3.8, because it runs inside old environments.
"""
import ast
import contextlib
import importlib
import io
import inspect
import types
import warnings


def _third_party(module):
    """Installed packages only. Builtins, the standard library and user code do not count."""
    top = (module or "").split(".")[0]
    try:
        where = getattr(importlib.import_module(top), "__file__", None) or ""
    except BaseException:
        return False
    return "site-packages" in where


def _owner(value):
    if isinstance(value, types.ModuleType):
        return ["module", value.__name__, ""]
    kind = value if isinstance(value, type) else type(value)
    return ["class", kind.__module__, kind.__qualname__]


class _Instrument(ast.NodeTransformer):
    """x.y(1, k=2) becomes __used__(x, "y", 1, ["k"])(1, k=2)."""

    @staticmethod
    def _shape(call):
        if any(isinstance(a, ast.Starred) for a in call.args) or any(
                k.arg is None for k in call.keywords):
            return None, None
        return len(call.args), [k.arg for k in call.keywords]

    def _wrap(self, node, shape=(None, None)):
        return ast.Call(ast.Name("__used__", ast.Load()),
                        [self.visit(node.value), ast.Constant(node.attr),
                         ast.Constant(shape[0]), ast.Constant(shape[1] and tuple(shape[1]) or ())],
                        [])

    def visit_Attribute(self, node):
        if isinstance(node.ctx, ast.Load):
            return self._wrap(node)
        return self.generic_visit(node)

    def visit_Call(self, node):
        shape = self._shape(node)
        if isinstance(node.func, ast.Attribute):
            func = self._wrap(node.func, shape)
        elif isinstance(node.func, ast.Name) and node.func.id != "super":
            func = ast.Call(ast.Name("__called__", ast.Load()),
                            [node.func, ast.Constant(shape[0]), ast.Constant(tuple(shape[1] or ()))], [])
        else:
            func = self.visit(node.func)
        return ast.Call(func, [self.visit(a) for a in node.args],
                        [self.visit(k) for k in node.keywords])


def trace(cells, namespace):
    """Run known-good cells and return the sorted entries that hold in this environment."""
    entries = set()

    def used(value, attr, count, keywords):
        kind, module, name = _owner(value)
        if _third_party(module) and (kind == "module" or hasattr(
                value if isinstance(value, type) else type(value), attr)):
            entries.add((kind, module, name, attr, count, tuple(keywords)))
        return getattr(value, attr)

    def called(function, count, keywords):
        module, name = getattr(function, "__module__", None), getattr(function, "__name__", None)
        if isinstance(module, str) and isinstance(name, str) and _third_party(module):
            entries.add(("function", module, "", name, count, tuple(keywords)))
        return function

    namespace = dict(namespace, __used__=used, __called__=called)
    with contextlib.redirect_stdout(io.StringIO()):
        _replay(cells, namespace, entries)
    return sorted((list(e[:5]) + [list(e[5])] for e in entries if check(e) is None), key=repr)


def _replay(cells, namespace, entries):
    for cell in cells:
        tree = ast.parse(cell)
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module and not node.level \
                    and _third_party(node.module):
                entries.update(("import", node.module, "", a.name, None, ()) for a in node.names
                               if a.name != "*")
            elif isinstance(node, ast.Import):
                entries.update(("import", a.name, "", "", None, ()) for a in node.names
                               if _third_party(a.name))
        tree = ast.fix_missing_locations(_Instrument().visit(tree))
        exec(compile(ast.Interactive(tree.body), "<trace>", "single"), namespace)


def names_in_text(cells, aliases):
    """The control: entries readable from the source alone, such as np.NaN. Nothing is run."""
    entries, known = set(), dict(aliases)
    tree = ast.parse("".join(cells))
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                entries.add(("import", a.name, "", "", None, ()))
                known[a.asname or a.name.split(".")[0]] = a.name if a.asname else a.name.split(".")[0]
        elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
            for a in node.names:
                if a.name != "*":
                    entries.add(("import", node.module, "", a.name, None, ()))
                    known[a.asname or a.name] = f"{node.module}.{a.name}"
    calls = {id(n.func): _Instrument._shape(n) for n in ast.walk(tree) if isinstance(n, ast.Call)}
    for node in ast.walk(tree):
        chain, base = [], node
        while isinstance(base, ast.Attribute):
            chain.append(base.attr)
            base = base.value
        if chain and isinstance(base, ast.Name) and base.id in known:
            count, keywords = calls.get(id(node), (None, None))
            entries.add(("module", ".".join([known[base.id], *chain[:0:-1]]), "", chain[0], count,
                         tuple(keywords or ())))
    return sorted((list(e[:5]) + [list(e[5])] for e in entries if check(e) is None), key=repr)


def _find(kind, module, name):
    """The owner object, or None when it cannot be located and nothing can be said."""
    try:
        value = importlib.import_module(module)
        for part in name.split(".") if name else ():
            value = getattr(value, part)
        return value
    except BaseException:
        if kind != "class":
            return None
    try:                                 # a class whose private home moved
        return getattr(importlib.import_module(module.split(".")[0]), name)
    except BaseException:
        return None


def check(entry):
    """None if the entry holds or cannot be judged, otherwise a short reason."""
    kind, module, name, attr, count, keywords = entry
    if kind == "import":
        try:
            value = importlib.import_module(module)
        except ImportError as error:
            return f"cannot import {module}: {error}"[:300]
        except BaseException:
            return None
        if attr and not _has(value, attr):
            try:
                importlib.import_module(f"{module}.{attr}")
            except BaseException:
                return f"{module} no longer provides {attr}"
        return None
    owner = _find(kind, module, name)
    if owner is None:
        return None
    label = f"{module}.{name}".rstrip(".")
    if not _has(owner, attr):
        return None if kind == "function" else f"{label} no longer has {attr}"
    if count is None:
        return None
    if kind == "class":
        # A removed method can survive as a class attribute that raises on use (numpy 2).
        # Entries that were never methods are dropped at trace time, so this cannot misfire.
        try:
            static = inspect.getattr_static(owner, attr)
        except AttributeError:
            static = None
        if isinstance(static, (types.GetSetDescriptorType, types.MemberDescriptorType, property)):
            return f"{label}.{attr} is no longer a method"
    member = getattr(owner, attr)
    try:
        signature = inspect.signature(member)
    except (TypeError, ValueError):
        return None
    bound = kind == "class" and _needs_self(owner, attr)
    try:
        signature.bind(*[None] * (count + bound), **dict.fromkeys(keywords))
    except TypeError as error:
        return f"{label}.{attr}: {error}"
    return None


def _needs_self(owner, attr):
    """Looked up on the class, an ordinary method still expects its instance."""
    try:
        raw = inspect.getattr_static(owner, attr)
    except AttributeError:
        return False
    if isinstance(raw, (staticmethod, classmethod, type, types.BuiltinFunctionType,
                        types.ClassMethodDescriptorType)):
        return False
    return callable(raw)


def _has(owner, attr):
    try:
        getattr(owner, attr)
        return True
    except AttributeError:
        return False
    except BaseException:
        return True


def missing(footprints):
    """{key: [reasons]} for many footprints at once. Shared entries are checked once."""
    known, out = {}, {}
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        for key, entries in footprints.items():
            for entry in entries:
                entry = (*entry[:5], tuple(entry[5]))
                if entry not in known:
                    known[entry] = check(entry)
                if known[entry]:
                    out.setdefault(key, []).append(known[entry])
    return out
