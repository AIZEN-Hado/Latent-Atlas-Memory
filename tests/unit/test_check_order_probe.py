import unittest

from tools.probe_check_order import File, POLICIES, fit, record, replay


class CheckOrderProbe(unittest.TestCase):
    def test_replay_uses_measured_grammar_outcome(self):
        sources = [("z.py", b"x = 1\n"),
                   ("package/fast.py", b"match 1:\n  case 1: pass\n")]
        for policy in POLICIES:
            with self.subTest(policy=policy):
                self.assertFalse(replay(record(sources, 8), policy, 8, {})[0])
                self.assertTrue(replay(record(sources, 11), policy, 11, {})[0])

    def test_excludes_all_repositories_from_target_owner(self):
        failed = File("tests/test_a.py", "test", 42, True)
        passed = File("tests/test_a.py", "test", 42, False)
        stats = fit({("same/one", 9): [failed], ("same/two", 9): [failed],
                     ("other/one", 9): [passed]}, "same")
        self.assertEqual(stats[("test", 9)], [0, 1])

    def test_smaller_file_first_stops_after_failure(self):
        files = [File("a.py", "tool", 100, False), File("b.py", "tool", 5, True)]
        self.assertEqual(replay(files, "smallest", 8, {}), (False, 1, 5))
