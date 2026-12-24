import importlib
from pathlib import Path
import sys
import tempfile
import unittest

from atlas import footprint
from atlas.expiry import Expiry

OLD = '''
class Table:
    rows = 0
    def append(self, row, copy=True): return self
    def mean(self, level=None): return 1
    @classmethod
    def make(cls, n): return cls()
    @staticmethod
    def zero(): return 0
def load(path, sep=","): return Table()
def info(t): return "x"
def odd(*a, **k): return a
'''
NEW = '''
class Table:
    rows = 0
    def mean(self): return 1
    @classmethod
    def make(cls, n): return cls()
    @staticmethod
    def zero(): return 0
def load(path, *, sep=","): return Table()
def odd(*a, **k): return a
def __getattr__(name):
    raise AttributeError(f"{name} was removed")
'''


class TestFootprint(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.site = Path(folder.name) / "site-packages"
        self.site.mkdir()
        sys.path.insert(0, str(self.site))
        self.addCleanup(sys.path.remove, str(self.site))
        self.addCleanup(sys.modules.pop, "fakelib", None)

    def install(self, source):
        (self.site / "fakelib.py").write_text(source)
        sys.modules.pop("fakelib", None)
        importlib.invalidate_caches()
        sys.dont_write_bytecode = True
        for cached in self.site.glob("__pycache__/*"):
            cached.unlink()
        return importlib.import_module("fakelib")

    def gone(self, code, upgrade=NEW):
        module = self.install(OLD)
        entries = footprint.trace([code], {"fakelib": module})
        self.assertEqual(footprint.missing({"x": entries}), {})
        self.install(upgrade)
        return footprint.missing({"x": entries}).get("x", [])

    def test_removed_function_method_and_import(self):
        self.assertTrue(self.gone("fakelib.info(1)\n"))
        self.assertTrue(self.gone("t = fakelib.load('p'); t.append(1)\n"))
        self.assertTrue(self.gone("from fakelib import info\n"))

    def test_method_left_behind_as_a_raising_attribute(self):
        stub = NEW.replace("class Table:", """class Table:
    @property
    def append(self):
        raise AttributeError("append was removed")""")
        self.assertTrue(self.gone("t = fakelib.load('p'); t.append(1)\n", stub))
        self.assertFalse(self.gone("fakelib.Table.rows\n", stub))

    def test_changed_arguments(self):
        self.assertTrue(self.gone("fakelib.load('p', ',')\n"))
        self.assertTrue(self.gone("fakelib.load('p').mean(level=1)\n"))
        self.assertFalse(self.gone("fakelib.load('p', sep=',')\n"))
        self.assertFalse(self.gone("fakelib.load('p').mean()\n"))

    def test_harmless_code_raises_no_alarm(self):
        for code in ("fakelib.Table.make(3).rows\n", "fakelib.Table.zero()\n",
                     "fakelib.odd(1, 2, z=3)\n", "[x.strip() for x in ['a ']]\n",
                     "a = [1]; fakelib.odd(*a)\n"):
            self.assertEqual(self.gone(code), [], code)

    def test_text_check_sees_module_names_but_not_methods(self):
        module = self.install(OLD)
        read = [footprint.names_in_text([c], {"fakelib": "fakelib"}) for c in
                ("fakelib.info(1)\n", "t = fakelib.load('p')\nt.append(1)\n")]
        self.assertTrue(module)
        self.install(NEW)
        self.assertEqual([bool(footprint.missing({"x": e})) for e in read], [True, False])


class TestExpiry(unittest.TestCase):
    old, new = {"lib": "1.9.0"}, {"lib": "2.0.0"}

    def test_something_gone_is_withheld_without_a_run(self):
        store = Expiry()
        store.learn("a", "lib", "lib.info()", self.old)
        self.assertFalse(store.withhold("a", self.new))
        self.assertTrue(store.withhold("a", self.new, ["lib no longer has info"]))

    def test_dated_notice_expires_on_its_date(self):
        store = Expiry()
        note = ["DeprecationWarning: info is deprecated and will be removed in version 2.0."]
        store.learn("a", "lib", "lib.info()", self.old, note)
        self.assertFalse(store.withhold("a", {"lib": "1.10.0"}))
        self.assertTrue(store.withhold("a", self.new))

    def test_a_failure_raises_risk_only_for_lessons_sharing_the_name(self):
        store = Expiry()
        for key, code in (("a", "lib.info(x)"), ("b", "lib.info(y)"), ("c", "lib.load(z)")):
            store.learn(key, "lib", code, self.old)
        before = store.risk("b", self.new), store.risk("c", self.new)
        store.observe("a", self.new, "fail", message="no attribute 'info'")
        self.assertGreater(store.risk("b", self.new), before[0] + .2)
        # One failure also makes the whole release a little more suspect.
        self.assertTrue(before[1] < store.risk("c", self.new) < store.risk("b", self.new) - .2)

    def test_a_later_pass_clears_the_suspicion(self):
        store = Expiry()
        for key in "ab":
            store.learn(key, "lib", "lib.info()", self.old)
        store.observe("a", self.new, "fail", message="info")
        raised = store.risk("b", self.new)
        store.observe("b", self.new, "pass")
        self.assertLess(store.risk("b", self.new), raised / 3)


if __name__ == "__main__":
    unittest.main()
