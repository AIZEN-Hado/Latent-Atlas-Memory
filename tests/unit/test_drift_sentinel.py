import unittest

from atlas.drift_sentinel import choose_direction


class SentinelTests(unittest.TestCase):
    def test_direction_reversal(self):
        self.assertEqual(choose_direction(16, 16), 1)
        self.assertEqual(choose_direction(0, 16), -1)

    def test_weak_and_sparse_abstain(self):
        self.assertEqual(choose_direction(8, 16), 0)
        self.assertEqual(choose_direction(1, 1), 0)

    def test_invalid_counts_and_parameters(self):
        for args in ((-1, 16), (17, 16), (0, 0), (100, 129)):
            with self.subTest(args=args), self.assertRaises(ValueError):
                choose_direction(*args)
        with self.assertRaises(ValueError):
            choose_direction(16, 16, hurdle=.4)
