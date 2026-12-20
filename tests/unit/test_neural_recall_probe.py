import unittest

from tools.neural_recall_probe import corpus, fit, frequency


class NeuralRecallControls(unittest.TestCase):
    def test_frequency_control_passes_stable_but_not_invisible_shift(self):
        learner = frequency(list(corpus(0, 3)))
        self.assertTrue(all(max(row, key=lambda e: learner(e.x)).helpful
                            for row in corpus(1000, 2)))
        self.assertFalse(any(max(row, key=lambda e: learner(e.x)).helpful
                             for row in corpus(2000, 2, drift=True)))

    def test_small_neural_score_is_bounded_and_fits_known_outcomes(self):
        learner = fit(list(corpus(0, 8)), 8, 73)
        self.assertTrue(all(0.0 < learner(e.x) < 1.0 for row in corpus(1000, 1) for e in row))
        self.assertTrue(all(max(row, key=lambda e: learner(e.x)).helpful
                            for row in corpus(1000, 1)))
