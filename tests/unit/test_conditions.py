import unittest

from atlas.conditions import Outcome, fit


class TestConditionInference(unittest.TestCase):
    def test_infers_two_inputs_and_ignores_an_unseen_irrelevant_value(self):
        rows = [Outcome(str(i), dict(lock=lock, tool=tool, theme=theme),
                        lock == "on" and tool == "new")
                for i in range(4) for lock in ("on", "off")
                for tool in ("new", "old") for theme in ("light", "dark")]
        model = fit(rows, ["theme", "tool", "lock"])
        self.assertIs(model.predict(dict(lock="on", tool="new", theme="sepia")), True)
        self.assertIs(model.predict(dict(lock="off", tool="new")), False)
        self.assertIsNone(model.predict(dict(lock="on")))
        self.assertIsNone(model.predict(dict(lock="on", tool="next")))

    def test_confounded_inputs_do_not_resolve_on_arbitrary_feature_order(self):
        rows = [Outcome(str(i), dict(lock=v, tool=v), v == "on")
                for i in range(4) for v in ("on", "off")]
        model = fit(rows, ["lock", "tool"])
        self.assertIs(model.predict(dict(lock="on", tool="on")), True)
        self.assertIsNone(model.predict(dict(lock="on", tool="off")))

    def test_repetitions_do_not_replace_independent_workspaces(self):
        rows = [Outcome("one", {"tool": v}, v == "on")
                for _ in range(50) for v in ("on", "off")]
        self.assertIsNone(fit(rows, ["tool"]).predict({"tool": "on"}))

    def test_workspace_with_reversed_effect_is_not_averaged_away(self):
        rows = [Outcome(str(i), {"tool": v}, (v == "on") != (i == 7))
                for i in range(8) for v in ("on", "off")]
        self.assertIsNone(fit(rows, ["tool"]).predict({"tool": "on"}))

    def test_outcome_labels_are_required_on_both_sides(self):
        rows = [Outcome(str(i), {"tool": v}, True)
                for i in range(8) for v in ("on", "off")]
        self.assertIsNone(fit(rows, ["tool"]).predict({"tool": "on"}))
