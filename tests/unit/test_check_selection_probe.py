import unittest

from tools.check_selection_probe import Check, choose, run


class CheckSelectionProbe(unittest.TestCase):
    def test_only_affordable_checks_can_be_selected(self):
        checks = [Check("expensive", (1, 1), 3), Check("safe", (1, 0), 1)]
        self.assertEqual(choose(checks, lambda x: 100 if x == (1, 1) else 1).name, "safe")
        self.assertIsNone(choose(checks[:1]))

    def test_live_check_detects_regression_and_replay_is_equivalent(self):
        rows = run()["results"]
        self.assertEqual(rows["stable-mixed"]["full-replay"], rows["stable-mixed"]["compact-state"])
        self.assertEqual(rows["changed-revision"]["cheapest"], rows["changed-revision"]["compact-state"])
        self.assertGreater(rows["stable-mixed"]["compact-state"]["detected"],
                           rows["stable-mixed"]["cheapest"]["detected"])
