import unittest

from atlas.transition_memory import TransitionMemory


class TransitionMemoryTests(unittest.TestCase):
    def test_one_exposure_generalizes_only_identifiable_direction(self):
        memory = TransitionMemory("current")
        memory.observe("current", (1, 1), 1)
        self.assertEqual(memory.predict("current", (2, 2)), 2)
        self.assertIsNone(memory.predict("current", (1, 0)))
        self.assertIsNone(memory.predict("other-revision", (2, 2)))

    def test_joint_and_atomic_observations_identify_new_action(self):
        memory = TransitionMemory("current")
        memory.observe("current", (1, 1), 1)
        memory.observe("current", (1, 0), 0)
        self.assertEqual(memory.predict("current", (1, 2)), 2)

    def test_conflicts_remove_confident_prediction(self):
        memory = TransitionMemory("current")
        memory.observe("current", (1, 0), 0)
        memory.observe("current", (1, 0), 1)
        self.assertIsNone(memory.predict("current", (2, 0)))
        with self.assertRaises(ValueError):
            memory.observe("different", (1, 0), 0)
