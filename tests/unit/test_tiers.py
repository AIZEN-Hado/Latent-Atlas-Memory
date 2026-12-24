from pathlib import Path
import tempfile
import unittest

from atlas.tiers import Tiers, tokens


class TestTiers(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "tiers.sqlite"
        self.t = Tiers(self.path)
        self.addCleanup(lambda: self.t.close())

    def flood(self, n=300):
        for i in range(n):
            self.t.add("result", f"log line {i} nothing of interest\n" * 40, f"cmd {i}")

    def test_size_is_fixed_and_early_facts_survive(self):
        self.t.add("goal", "Ship the export feature")
        self.t.add("rule", "Never touch the billing tables")
        fact = self.t.add("result", "retry_limit is set in settings/queue.py to 7", "grep")
        self.flood()
        for budget in (500, 2000, 8000):
            got = self.t.context("why does the queue stop: retry_limit", budget)
            self.assertLessEqual(tokens(got), budget)
            for part in ("Ship the export", "billing tables", "queue.py to 7", "log line 299"):
                self.assertIn(part, got)
        self.assertEqual(self.t.open(fact), "retry_limit is set in settings/queue.py to 7")

    def test_words_find_identifiers(self):
        self.t.add("result", "def get_user_name(row): ...", "a.py")
        self.t.add("result", "class PaymentGateway: ...", "b.py")
        self.assertEqual(self.t.search("the user name is wrong")[0][2], "a.py")
        self.assertEqual(self.t.search("payment gateway")[0][2], "b.py")

    def test_old_copies_are_archived_but_not_recalled(self):
        first = self.t.add("result", "def connect(host): ...", "db.py")
        self.assertEqual(self.t.add("result", "def connect(host): ...", "db.py"), first)
        self.t.add("result", "def connect(host, timeout): ...", "db.py")
        self.flood(30)
        got = self.t.context("call connect")
        self.assertIn("timeout", got)
        self.assertNotIn("connect(host):", got)
        self.assertEqual(len(self.t.search("connect", old=True)), 2)
        self.assertIn("connect(host):", self.t.open(first))

    def test_decisions_can_be_corrected(self):
        old = self.t.add("decision", "Store dates as text")
        self.t.replace(old, "decision", "Store dates as UTC integers")
        got = self.t.context("dates")
        self.assertIn("UTC", got)
        self.assertNotIn("as text", got)
        with self.assertRaises(ValueError):
            self.t.replace(old, "decision", "again")

    def test_next_session_recalls_this_one_but_not_its_goal(self):
        self.t.add("goal", "Finish the parser")
        self.t.add("note", "The tokenizer drops trailing commas")
        self.t.close()
        self.t = Tiers(self.path, "second")
        self.t.add("goal", "Write docs")
        got = self.t.context("tokenizer commas")
        self.assertIn("drops trailing", got)
        self.assertNotIn("goal: Finish", got)

    def test_too_many_rules_never_break_the_budget(self):
        for i in range(400):
            self.t.add("decision", f"decision number {i} " + "x" * 60)
        got = self.t.context("anything", 1000)
        self.assertLessEqual(tokens(got), 1000)
        self.assertIn("did not fit", got)


if __name__ == "__main__":
    unittest.main()
