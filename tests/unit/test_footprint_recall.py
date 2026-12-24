"""Recall against a library that changes underneath the memory."""
import importlib
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest

from atlas import Atlas, Event, Query, Workspace, footprint

OLD = '''
NaN = float("nan")
nan = NaN
def fill(n, value, copy=True): return [value] * n
'''
NEW = '''
nan = float("nan")
def fill(n, value): return [value] * n
'''
ASK = Query("q", "blank-row")


class TestFootprintRecall(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.site = Path(folder.name) / "site-packages"
        self.site.mkdir()
        sys.path.insert(0, str(self.site))
        self.addCleanup(sys.path.remove, str(self.site))
        self.addCleanup(sys.modules.pop, "numlike", None)
        sys.dont_write_bytecode = True
        self.path = Path(folder.name) / "atlas.sqlite"
        self.store = Atlas(self.path)
        self.addCleanup(lambda: self.store.close())
        self.n = 0

    def install(self, source):
        (self.site / "numlike.py").write_text(source)
        sys.modules.pop("numlike", None)
        importlib.invalidate_caches()
        return importlib.import_module("numlike")

    def learn(self, code, verified="pass", notices=()):
        module = self.install(OLD)
        self.n += 1
        used = footprint.trace([code], {"numlike": module})
        self.store.record(Event(f"e{self.n}", self.n, f"s{self.n}", "repo", ASK.topic, code,
                                "pass", verified, {}, footprint=used,
                                notices=notices))

    def ask(self):
        return self.store.recall(ASK, Workspace("repo", {}))

    def test_a_removed_name_makes_the_memory_stale_and_says_why(self):
        self.learn("numlike.fill(3, numlike.NaN)\n")
        self.assertEqual(self.ask().status, "applicable")
        self.install(NEW)
        got = self.ask()
        self.assertEqual((got.status, got.action, got.evidence), ("stale", None, ("e1",)))
        self.assertTrue(any("NaN" in m for m in got.missing))
        self.store.check_footprints = False
        self.assertEqual(self.ask().status, "applicable")

    def test_the_last_notice_comes_back_as_a_hint(self):
        note = "DeprecationWarning: NaN is deprecated, use nan instead"
        self.learn("numlike.fill(3, numlike.NaN)\n", notices=[note])
        self.install(NEW)
        self.assertEqual(self.ask().hints, (note,))

    def test_a_changed_argument_is_caught(self):
        self.learn("numlike.fill(3, 0, copy=False)\n")
        self.install(NEW)
        got = self.ask()
        self.assertEqual(got.status, "stale")
        self.assertTrue(any("copy" in m for m in got.missing))

    def test_a_surviving_alternative_is_used_instead(self):
        self.learn("numlike.fill(3, numlike.NaN)\n")
        self.learn("numlike.fill(3, numlike.nan)\n")
        self.install(NEW)
        got = self.ask()
        self.assertEqual((got.status, got.action), ("applicable", "numlike.fill(3, numlike.nan)\n"))
        self.assertNotIn("e1", got.evidence)

    def test_footprints_survive_a_restart(self):
        self.learn("numlike.fill(3, numlike.NaN)\n")
        self.store.close()
        self.store = Atlas(self.path)
        self.install(NEW)
        self.assertEqual(self.ask().status, "stale")

    def test_a_version_2_journal_opens_and_keeps_its_events(self):
        self.store.close()
        old = Path(self.path.parent) / "v2.sqlite"
        db = sqlite3.connect(old)
        db.executescript("""CREATE TABLE events(event_id TEXT PRIMARY KEY, seq INTEGER NOT NULL,
            source TEXT NOT NULL, repo TEXT NOT NULL, topic TEXT NOT NULL, action TEXT NOT NULL,
            claimed TEXT NOT NULL, verified TEXT, env TEXT NOT NULL, access TEXT NOT NULL,
            kind TEXT NOT NULL);
            INSERT INTO events VALUES('a',1,'s','repo','blank-row','x','pass','pass','{}',
            'public','episode');""")
        db.commit()
        db.close()
        self.store = Atlas(old)
        self.assertEqual((self.store.history("a").footprint, self.store.history("a").notices),
                         ((), ()))
        self.assertEqual(self.ask().action, "x")


if __name__ == "__main__":
    unittest.main()
