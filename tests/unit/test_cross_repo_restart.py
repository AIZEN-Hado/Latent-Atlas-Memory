import unittest

from tools.cross_repo_restart_pilot import FIXTURES, bounded_expression, packet, patch


class CrossRepositoryProbe(unittest.TestCase):
    def test_control_expressions_fit_the_public_interface(self):
        for fixture in FIXTURES:
            with self.subTest(repo=fixture.repo):
                self.assertEqual(bounded_expression(fixture.correct, fixture), fixture.correct)
                self.assertEqual(patch(fixture, fixture.anchor, fixture.mutation),
                                 "return " + fixture.mutation)

    def test_unapproved_calls_and_attributes_are_rejected(self):
        for fixture in FIXTURES:
            for expression in ("globals()", "value.__dict__", "attribute.__class__", "width\nmax(width)"):
                with self.subTest(repo=fixture.repo, expression=expression), self.assertRaises(ValueError):
                    bounded_expression(expression, fixture)

    def test_packet_contains_no_answer_or_hidden_inputs(self):
        fixture = FIXTURES[0]
        text = "class Measurement:\n    def with_minimum(self):\n        return Measurement(width, width)"
        data = packet(fixture, text, [{"note": "failed control"}])
        self.assertEqual(data["hints"], [{"note": "failed control"}])
        self.assertNotIn(fixture.correct, repr(data))
        self.assertNotIn(fixture.hidden[0], repr(data))
