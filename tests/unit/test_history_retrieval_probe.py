import unittest

from tools.history_retrieval_probe import run


class HistoryRetrievalProbe(unittest.TestCase):
    def test_registered_exact_matches_same_rules_in_flat_scan(self):
        rows = run(2, 4)["by_arm"]
        guarded = rows["indexed-registered"]
        self.assertEqual(guarded, rows["flat-registered"])
        self.assertEqual(guarded["renamed"]["correct"], 4)
        self.assertEqual(guarded["conflict"]["needed-abstention"], 4)
        self.assertEqual(guarded["revoked"]["needed-abstention"], 4)
        self.assertEqual(rows["indexed-exact"]["renamed"]["miss"], 4)
