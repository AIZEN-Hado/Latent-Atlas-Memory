from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from atlas import Evidence, Query, State, Store


class EngineContract(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "atlas.sqlite"
        self.access = {("repo", None), ("repo", "team")}
        self.inputs = (("config", "a"), ("tests", "b"))
        self.store = self.open_store()

    def open_store(self):
        store = Store(self.path, can_read=lambda w, s: (w, s) in self.access)
        self.addCleanup(store.close)
        return store

    def event(self, eid="one", claim="use adapter", scope="team", verified=True, inputs=None):
        return Evidence(eid, "repo", "migration", scope, self.inputs if inputs is None else inputs,
                        claim, verified)

    def query(self, inputs=None, max_chars=2000):
        return self.store.recall(Query("repo", "migration",
                                       self.inputs if inputs is None else inputs, max_chars))

    def test_canonical_input_order_and_persistence(self):
        self.store.record(self.event())
        self.store = self.open_store()
        result = self.query(self.inputs[::-1])
        self.assertEqual((result.state, result.claim, result.evidence_id),
                         (State.APPLICABLE, "use adapter", "one"))

    def test_outdated_and_missing_versions_do_not_supply_claims(self):
        self.assertEqual(self.query().state, State.UNKNOWN)
        self.store.record(self.event())
        stale = self.query((("config", "changed"), ("tests", "b")))
        self.assertEqual(stale.state, State.STALE)
        self.assertIsNone(stale.claim)
        self.assertIsNone(stale.evidence_id)

    def test_verified_conflict_and_unverified_observation(self):
        self.store.record(self.event("note", "do not use adapter", verified=False))
        self.assertEqual(self.query().state, State.UNKNOWN)
        self.store.record(self.event())
        self.assertEqual(self.query().state, State.APPLICABLE)
        self.store.record(self.event("contradiction", "avoid adapter"))
        self.assertEqual(self.query().state, State.CONFLICT)
        self.assertIsNone(self.query().claim)

    def test_revocation_hides_existence_and_conflicts(self):
        self.store.record(self.event())
        self.store.record(self.event("private", "avoid adapter", scope="private"))
        self.assertEqual(self.query().state, State.APPLICABLE)
        self.access.remove(("repo", "team"))
        self.assertEqual(self.query().state, State.UNKNOWN)
        self.assertEqual(self.query((("config", "changed"),)).state, State.UNKNOWN)
        self.assertIsNone(self.store.history("one"))
        self.assertIsNone(self.store.history("private"))
        self.access.remove(("repo", None))
        self.assertEqual(self.query().state, State.DENIED)

    def test_duplicate_replay_is_idempotent_but_rewrite_is_not(self):
        self.store.record(self.event())
        self.store.record(self.event())
        with self.assertRaises(ValueError):
            self.store.record(self.event(claim="silently rewrite"))
        self.assertEqual(self.store.history("one").claim, "use adapter")
        with self.assertRaises(ValueError):
            self.store.record(self.event("missing-inputs", inputs=()))

    def test_budget_does_not_expose_partial_evidence(self):
        self.store.record(self.event())
        result = self.query(max_chars=3)
        self.assertEqual(result.state, State.APPLICABLE)
        self.assertTrue(result.truncated)
        self.assertIsNone(result.claim)
        self.assertIsNone(result.evidence_id)
