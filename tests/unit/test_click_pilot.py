import unittest

from tools.restart_click_pilot import TASKS, patched, validate_expression


class ClickRepairHarness(unittest.TestCase):
    def test_accepts_expected_bounded_expressions(self):
        rows, width = TASKS
        self.assertEqual(validate_expression('row + ("",) * (col_count - len(row))', rows),
                         'row + ("",) * (col_count - len(row))')
        self.assertEqual(validate_expression("term_len(col)", width), "term_len(col)")

    def test_rejects_execution_or_lookup_outside_the_repair(self):
        for text in ("globals()", "col.__class__", "col.strip().strip()", "len(col) ** 8",
                     "len(col)\nlen(col)", '"a" * (100 * 100)'):
            with self.subTest(text=text), self.assertRaises(ValueError):
                validate_expression(text, TASKS[1])

    def test_patch_requires_exactly_one_trusted_anchor(self):
        task = TASKS[0]
        self.assertEqual(patched("  " + task.line, task, "row"), "  yield row")
        with self.assertRaises(ValueError):
            patched("pass", task, "row")
