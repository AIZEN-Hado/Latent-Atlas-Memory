import tempfile
import unittest
from pathlib import Path

from atlas.check_receipts import CheckContract, record_check, reusable_pass
from atlas.store import Store


class CheckReceiptTests(unittest.TestCase):
    def test_restart_and_fail_closed_inputs(self):
        with tempfile.TemporaryDirectory() as temp:
            db = Path(temp) / "receipt.sqlite"
            contract = CheckContract("theme", "v1", frozenset(("source", "env")))
            initial = {"source": "digest-1", "env": "known-unset"}
            engine = Store(db, can_read=lambda *_: True)
            record_check(engine, contract, "wk", event_id="a", scope="scope",
                         values=initial, passed=True)
            engine.close()
            visible = True
            engine = Store(db, can_read=lambda workspace, scope: scope is None or visible)
            try:
                self.assertTrue(reusable_pass(engine, contract, "wk", initial))
                for bad in ({"source": "digest-1"}, {"source": "digest-1", "env": None},
                            {"source": "digest-1", "env": "now-set"},
                            {**initial, "unmodeled-input": "unexpected"}):
                    self.assertFalse(reusable_pass(engine, contract, "wk", bad))
                self.assertFalse(reusable_pass(engine, CheckContract("theme", "v2", contract.required),
                                               "wk", initial))
                visible = False
                self.assertFalse(reusable_pass(engine, contract, "wk", initial))
            finally:
                engine.close()

    def test_contradictory_verified_outcome_blocks_reuse(self):
        store = Store(":memory:", can_read=lambda *_: True)
        self.addCleanup(store.close)
        spec = CheckContract("theme", "v1", frozenset(("route",)))
        for idx, answer in enumerate((True, False)):
            record_check(store, spec, "wk", event_id=str(idx), scope="scope",
                         values={"route": "same"}, passed=answer)
        self.assertFalse(reusable_pass(store, spec, "wk", {"route": "same"}))

    def test_incomplete_observation_cannot_be_written(self):
        store = Store(":memory:", can_read=lambda *_: True)
        self.addCleanup(store.close)
        spec = CheckContract("theme", "v1", frozenset(("route",)))
        with self.assertRaises(ValueError):
            record_check(store, spec, "wk", event_id="a", scope="scope", values={}, passed=True)
