import unittest

from tools.history_pair_smoke import run


class HistoryPairSmoke(unittest.TestCase):
    def test_pair_needs_the_correct_side_of_history(self):
        result = run()
        self.assertTrue(result["scripted_only"])
        self.assertEqual(result["passes"], {"no-history": 1, "matched": 2, "swapped": 0})
