import unittest

from tools.compare_patch_formats import TASKS, evaluate, grammar
import json


class PatchFormatControls(unittest.TestCase):
    def test_reference_answers_pass_shared_grader(self):
        candidates = ("max(0, end-start+1)", "max(low-value, 0, value-high)",
                      "first if len(first) <= len(second) else second",
                      "(left > threshold) != (right > threshold)")
        for task, expression in zip(TASKS, candidates):
            with self.subTest(task=task.name):
                self.assertEqual(evaluate(json.dumps({"expression": expression}), task)[1], 4)

    def test_expression_grammar_uses_only_explicit_names(self):
        rules = grammar(("start", "end"))
        self.assertIn('"start"', rules)
        self.assertNotIn("import", rules)
        with self.assertRaises(ValueError):
            grammar(('x" | "y',))
