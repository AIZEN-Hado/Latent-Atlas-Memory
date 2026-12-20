import unittest

from atlas.precedence_state import PrecedenceState


class PrecedenceTests(unittest.TestCase):
    def test_composes_through_an_inactive_role(self):
        state = PrecedenceState.compile("s", ("a", "b", "c"),
                                        [("s", "a", "b"), ("s", "b", "c")])
        self.assertEqual(state.winner("s", ("c", "a")), "a")
        self.assertEqual(state.reach, (6, 4, 0))

    def test_does_not_cross_scope_or_invent_a_relation(self):
        state = PrecedenceState.compile("s", ("a", "b", "c"),
                                        [("s", "a", "b"), ("other", "b", "c")])
        self.assertIsNone(state.winner("s", ("c", "a")))
        self.assertIsNone(state.winner("other", ("b", "a")))
        self.assertIsNone(state.winner("s", ("d", "a")))

    def test_cycles_force_abstention(self):
        state = PrecedenceState.compile("s", ("a", "b"),
                                        [("s", "a", "b"), ("s", "b", "a")])
        self.assertIsNone(state.winner("s", ("a", "b")))
