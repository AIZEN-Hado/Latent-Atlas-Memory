import unittest

from atlas.diagnostic_value import PairedOutcome, calibrate


class PairedDiagnosticGate(unittest.TestCase):
    def test_repeated_copies_do_not_count_as_independent_evidence(self):
        row = PairedOutcome("one case", False, True)
        gate = calibrate("rev", [row] * 1000, extra_cost=0.1)
        self.assertEqual(gate.count, 1)
        self.assertFalse(gate.use_diagnostic("rev"))

    def test_scope_and_cost_override_observed_uplift(self):
        rows = [PairedOutcome(str(i), i % 2 == 0, True) for i in range(500)]
        cheap = calibrate("rev", rows, extra_cost=0.1)
        costly = calibrate("rev", rows, extra_cost=0.6)
        self.assertTrue(cheap.use_diagnostic("rev"))
        self.assertFalse(cheap.use_diagnostic("new"))
        self.assertFalse(cheap.use_diagnostic(None))
        self.assertFalse(costly.use_diagnostic("rev"))

    def test_empty_or_conflicting_evidence_cannot_certify(self):
        self.assertFalse(calibrate("rev", [], extra_cost=0.0).use_diagnostic("rev"))
        with self.assertRaises(ValueError):
            calibrate("rev", [PairedOutcome("x", True, True),
                              PairedOutcome("x", False, True)], extra_cost=0)
