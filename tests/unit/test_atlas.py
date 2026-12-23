from pathlib import Path
import tempfile
import unittest
from unittest import mock

from atlas import Atlas, Event, Query, Recall, Workspace, rules

ASK = Query("q", "migrate")


class TestAtlas(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "atlas.sqlite"
        self.store = Atlas(self.path)
        self.addCleanup(lambda: self.store.close())
        self.n = 0

    def add(self, action, verified, repo="old", **env_and_more):
        self.n += 1
        fields = {k: env_and_more.pop(k) for k in ("source", "access", "kind", "topic", "event_id")
                  if k in env_and_more}
        event = Event(**{"event_id": f"e{self.n}", "seq": self.n, "source": f"s{self.n}",
                         "repo": repo, "topic": "migrate", "action": action, "claimed": "pass",
                         "verified": verified, "env": env_and_more, **fields})
        self.store.record(event)
        return event

    def ask(self, repo="new", grants=("public",), budget=8, **env):
        return self.store.recall(ASK, Workspace(repo, env, frozenset(grants)), budget)

    def teach(self):
        """Database version decides the action. The operating system is irrelevant."""
        for system in ("linux", "mac", "bsd"):
            for db, good, bad in (("v1", "online", "offline"), ("v2", "offline", "online")):
                self.add(good, "pass", db=db, os=system)
                self.add(bad, "fail", db=db, os=system)

    def test_learned_condition_transfers_and_survives_restart(self):
        self.teach()
        first = self.ask(db="v2", os="linux")
        self.assertEqual((first.status, first.action), ("applicable", "offline"))
        self.assertEqual(self.ask(db="v1", os="mac").action, "online")
        self.store.close()
        self.store = Atlas(self.path)
        self.assertEqual(self.ask(db="v2", os="linux"), first)
        self.assertEqual(self.store.history(first.evidence[0]).action, "offline")

    def test_missing_or_unseen_deciding_condition_is_unknown_and_named(self):
        self.teach()
        for env in ({"os": "linux"}, {"os": "linux", "db": "v3"}):
            got = self.ask(**env)
            self.assertEqual((got.status, got.action), ("unknown", None))
            self.assertIn("db", got.needs)
        self.assertEqual(self.ask(db="v2", os="plan9").action, "offline")

    def test_old_success_is_stale_after_an_unseen_change(self):
        self.teach()
        self.add("online", "pass", repo="mine", db="v1", os="linux")
        self.assertEqual(self.ask(repo="mine", db="v3", os="linux").status, "stale")

    def test_local_disagreement_is_conflicting(self):
        for verdict in ("pass", "fail"):
            self.add("online", verdict, repo="mine", db="v1")
        got = self.ask(repo="mine", db="v1")
        self.assertEqual((got.status, set(got.evidence)), ("conflicting", {"e1", "e2"}))

    def test_claims_and_replayed_copies_are_not_support(self):
        for _ in range(9):
            self.add("online", None, db="v1")
        self.assertEqual(self.ask(db="v1").status, "unknown")
        self.add("online", "pass", source="same", repo="mine", db="v1")
        once = self.ask(db="v1")
        for _ in range(9):
            self.add("online", "pass", source="same", repo="mine", db="v1")
        self.assertEqual(self.ask(db="v1").status, once.status)

    def test_override_needs_verification_place_and_unchanged_environment(self):
        self.teach()
        self.add("manual", None, repo="mine", kind="override", db="v1", os="linux")
        self.assertEqual(self.ask(repo="mine", db="v1", os="linux").action, "online")
        rule = self.add("manual", "pass", repo="mine", kind="override", db="v1", os="linux")
        got = self.ask(repo="mine", db="v1", os="linux")
        self.assertEqual((got.action, got.evidence), ("manual", (rule.event_id,)))
        self.assertEqual(self.ask(repo="other", db="v1", os="linux").action, "online")
        moved = self.ask(repo="mine", db="v2", os="linux")
        self.assertEqual((moved.status, moved.needs), ("stale", ("db",)))

    def test_denied_evidence_never_leaks(self):
        self.add("secret", "pass", access="team", db="v1")
        got = self.ask(db="v1")
        self.assertEqual((got.status, got.action, got.evidence), ("denied", None, ()))
        self.assertIsNone(self.store.history("e1"))
        self.assertIsNotNone(self.store.history("e1", {"team"}))
        self.store.reveal_denied = False
        self.assertEqual(self.ask(db="v1").status, "unknown")
        self.teach()
        before = self.ask(db="v1", os="linux")
        for _ in range(20):
            self.add("secret", "pass", access="team", db="v1", os="linux")
        self.assertEqual(self.ask(db="v1", os="linux"), before)

    def test_record_is_idempotent_and_never_overwrites(self):
        self.add("online", "pass", event_id="same", source="s", db="v1")
        self.n -= 1
        self.add("online", "pass", event_id="same", source="s", db="v1")
        self.n -= 1
        with self.assertRaises(ValueError):
            self.add("online", "fail", event_id="same", source="s", db="v1")
        self.assertEqual(self.store.history("same").verified, "pass")

    def test_uncertain_recall_offers_a_lead_but_no_action(self):
        self.add("online", "pass", db="v1", os="linux")
        self.add("online", "pass", db="v1", os="mac")
        self.add("offline", "pass", db="v2", os="bsd")
        got = self.ask(db="v1", os="bsd")
        self.assertEqual((got.status, got.action, got.lead), ("unknown", None, "online"))
        self.assertTrue(.5 <= got.confidence < .8 and got.evidence)
        with self.assertRaises(ValueError):
            Recall("denied", lead="online")

    def test_silent_change_replaces_the_old_lesson(self):
        def runs(good, bad):
            for system in ("linux", "mac", "bsd", "sun"):
                self.add(good, "pass", os=system)
                self.add(bad, "fail", os=system)
        runs("online", "offline")
        self.assertEqual(self.ask(os="linux").action, "online")
        runs("offline", "online")
        got = self.ask(os="linux")
        self.assertEqual(got.action, "offline")
        self.assertTrue(all(int(e[1:]) > 8 for e in got.evidence))
        self.store.change = 0.
        self.assertNotEqual(self.ask(os="linux").action, "offline")

    def test_long_history_tries_a_bounded_number_of_changes(self):
        rows = [({"db": "v1"}, "a", True)] * 400
        with mock.patch("atlas.rules.infer", wraps=rules.infer) as spy:
            rules.infer_over_time(rows, {"db": "v1"})
        self.assertLessEqual(spy.call_count, 1 + 2 * rules.CUTS)

    def test_very_long_history_does_not_underflow(self):
        rows = [({"db": v}, a, a == good) for v, good in (("v1", "a"), ("v2", "b"))
                for a in "ab"] * 1000
        mass, _, start = rules.infer_over_time(rows, {"db": "v2"})
        self.assertEqual((max(mass, key=mass.get), start), ("b", 0))

    def test_budget_bounds_evidence(self):
        self.teach()
        for budget in (1, 2, 3):
            got = self.ask(budget=budget, db="v2", os="linux")
            self.assertTrue(got.action and 1 <= len(got.evidence) <= budget)
        with self.assertRaises(ValueError):
            self.ask(budget=0, db="v2")


if __name__ == "__main__":
    unittest.main()
