import unittest

from tools.adaptive_diagnostic_probe import PRIOR, Check, exact_value, run


class AdaptiveDiagnosticControls(unittest.TestCase):
    def test_exact_policy_can_choose_between_information_and_broad_check(self):
        options = (Check("diagnostic", 1), Check("A", 2), Check("B", 2), Check("broad", 4))
        score, best = exact_value(PRIOR, options, 3, 2)
        self.assertEqual(best.name, "diagnostic")
        self.assertEqual(score, 0.75)
        options = options[:-1] + (Check("broad", 3),)
        self.assertEqual(exact_value(PRIOR, options, 3, 2)[1].name, "diagnostic")

    def test_truthful_signal_helps_but_hidden_mirror_hurts(self):
        rows = run()["results"]
        self.assertEqual(rows["truthful"]["lookahead"]["detected"], 4)
        self.assertEqual(rows["invisible-mirror"]["lookahead"]["detected"], 0)
        self.assertEqual(rows["invisible-mirror"]["greedy"]["detected"], 2)
        self.assertGreater(rows["explicit-no-signal"]["lookahead"]["unexpected_evidence_fallbacks"], 0)
