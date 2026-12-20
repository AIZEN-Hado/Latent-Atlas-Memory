import unittest

from atlas.rejections import FailureScope, known_failed, record_failure
from atlas.store import Evidence, Store


class ScopedRejection(unittest.TestCase):
    def setUp(self):
        self.grant = True
        self.store = Store(":memory:", can_read=lambda workspace, scope:
                           workspace in {"repo", "other"} and (scope is None or self.grant))
        self.addCleanup(self.store.close)
        self.scope = FailureScope("repo", "format", "rev-1", "test-2")

    def test_only_exact_candidate_is_blocked(self):
        record_failure(self.store, self.scope, 'x + 1', event_id="a", access_scope="project")
        self.assertTrue(known_failed(self.store, self.scope, " (x+1) "))
        self.assertFalse(known_failed(self.store, self.scope, "1 + x"))
        self.assertFalse(known_failed(self.store, self.scope, "x + 2"))

    def test_input_checker_task_and_workspace_changes_do_not_inherit_veto(self):
        record_failure(self.store, self.scope, "x", event_id="a", access_scope="project")
        for target in (FailureScope("repo", "format", "rev-2", "test-2"),
                       FailureScope("repo", "format", "rev-1", "test-3"),
                       FailureScope("repo", "render", "rev-1", "test-2"),
                       FailureScope("other", "format", "rev-1", "test-2")):
            with self.subTest(target=target):
                self.assertFalse(known_failed(self.store, target, "x"))

    def test_revocation_disables_veto(self):
        record_failure(self.store, self.scope, "x", event_id="a", access_scope="project")
        self.grant = False
        self.assertFalse(known_failed(self.store, self.scope, "x"))

    def test_unverified_failure_is_not_authoritative(self):
        from atlas.rejections import candidate_key
        inputs = (("snapshot", "rev-1"), ("check_version", "test-2"),
                  ("python_ast", candidate_key("x")))
        self.store.record(Evidence("x", "repo", "failure:format", "project", inputs,
                                   "verified failure", False))
        self.assertFalse(known_failed(self.store, self.scope, "x"))
