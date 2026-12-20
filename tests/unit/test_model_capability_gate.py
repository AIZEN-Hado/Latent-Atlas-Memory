import unittest

from tools.model_capability_gate import TASKS, compiled, score


class CapabilityGateControls(unittest.TestCase):
    def test_reference_controls_pass(self):
        answers = ("(n + size - 1) // size", "max(lower, min(value, upper))",
                   "-1 if value < 0 else (1 if value > 0 else 0)",
                   "prefix + text if text else text")
        for task, answer in zip(TASKS, answers):
            with self.subTest(task=task.name):
                self.assertEqual(score(answer, task), len(task.examples))

    def test_development_gate_rejects_unapproved_shapes(self):
        for answer in ("print(n)", "n.__class__", "n**16", "n / size", "9" * 150):
            with self.subTest(answer=answer), self.assertRaises(ValueError):
                compiled(answer, TASKS[0])
