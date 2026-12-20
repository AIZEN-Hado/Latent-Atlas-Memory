import unittest

from atlas.check_loop import CheckJob, run_batch
from atlas.check_receipts import CheckContract, record_check, reusable_pass
from atlas.store import Store
from atlas.transition_memory import TransitionMemory


class CheckLoopControls(unittest.TestCase):
    def setUp(self):
        self.store = Store(":memory:", can_read=lambda *_: True)
        self.addCleanup(self.store.close)

    def test_forecast_prioritizes_but_does_not_certify_other_jobs(self):
        state = TransitionMemory("fixture")
        state.observe("fixture", (1, 0), 1)
        state.observe("fixture", (0, 1), 0)
        a = CheckContract("a", "v1", frozenset({"x"}))
        b = CheckContract("b", "v1", frozenset({"x"}))
        read = lambda: {"x": "current"}
        jobs = [CheckJob("b", (0, 1), 1, b, read, lambda: True, True),
                CheckJob("a", (1, 0), 1, a, read, lambda: False, True)]
        result = run_batch(self.store, "wk", "scope", jobs, budget=1, context="fixture", state=state)
        self.assertEqual([(r.job, r.status) for r in result.results],
                         [("a", "live-fail"), ("b", "budget-deferred")])

    def test_verified_cache_only_skips_its_own_action(self):
        contract = CheckContract("same", "v1", frozenset({"x"}))
        record_check(self.store, contract, "wk", event_id="old-pass", scope="scope",
                     values={"x": "known"}, passed=True)
        job = CheckJob("cache", (1, 0), 1, contract, lambda: {"x": "known"},
                       lambda: self.fail("verified cache should avoid the rerun"))
        result = run_batch(self.store, "wk", "scope", [job], budget=0, context="fixture")
        self.assertEqual(result.results[0].status, "verified-cache-pass")

    def test_changed_inputs_do_not_write_an_apparent_pass(self):
        values = {"x": "old"}
        contract = CheckContract("moving", "v1", frozenset({"x"}))
        def run():
            values["x"] = "new"
            return True
        job = CheckJob("moving", (1, 0), 1, contract, lambda: values, run, True)
        result = run_batch(self.store, "wk", "scope", [job], budget=1, context="fixture")
        self.assertEqual(result.results[0].status, "inputs-changed")
        self.assertFalse(reusable_pass(self.store, contract, "wk", {"x": "old"}))
        self.assertFalse(reusable_pass(self.store, contract, "wk", {"x": "new"}))

    def test_cache_miss_does_not_grant_live_permission(self):
        contract = CheckContract("private", "v1", frozenset({"x"}))
        job = CheckJob("unapproved", (1, 0), 1, contract, lambda: {},
                       lambda: self.fail("no permission to run"))
        result = run_batch(self.store, "wk", "scope", [job], budget=1, context="fixture")
        self.assertEqual(result.results[0].status, "live-not-authorized")
        self.assertEqual(result.spent, 0)
