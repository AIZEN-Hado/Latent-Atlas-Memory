import unittest

from atlas.store import Evidence, Query, State, Store


class ArchiveScopeLookup(unittest.TestCase):
    def test_miss_revalidates_each_scope_without_per_episode_checks(self):
        checks = []
        revoked = {"closed", "readable"}

        def access(workspace, scope):
            checks.append(scope)
            return scope not in revoked

        with self.subTest("archive"):
            store = Store(":memory:", can_read=access)
            self.addCleanup(store.close)
            for i in range(100):
                store.record(Evidence(str(i), "ws", "topic", "closed", (("rev", str(i)),),
                                      "historical check", True))
            store.record(Evidence("old", "ws", "topic", "readable", (("rev", "old"),),
                                  "historical check", True))
            query = Query("ws", "topic", (("rev", "recent"),))
            self.assertIs(store.recall(query).state, State.UNKNOWN)
            self.assertEqual(checks, [None, "closed", "readable"])
            revoked.remove("readable")
            self.assertIs(store.recall(query).state, State.STALE)

    def test_many_scopes_fallback_preserves_status(self):
        revoked = set(f"scope-{i:02}" for i in range(40))
        store = Store(":memory:", can_read=lambda workspace, scope: scope not in revoked)
        self.addCleanup(store.close)
        for index in range(40):
            store.record(Evidence(str(index), "ws", "topic", f"scope-{index:02}",
                                  (("rev", "past"),), "check", True))
        q = Query("ws", "topic", (("rev", "current"),))
        self.assertIs(store.recall(q).state, State.UNKNOWN)
        revoked.remove("scope-39")
        self.assertIs(store.recall(q).state, State.STALE)

    def test_less_and_greater_version_ranges_both_count_as_stale(self):
        store = Store(":memory:", can_read=lambda workspace, scope: True)
        self.addCleanup(store.close)
        store.record(Evidence("m", "ws", "topic", "public", (("rev", "m"),), "result", True))
        for revision in ("a", "z"):
            self.assertIs(store.recall(Query("ws", "topic", (("rev", revision),))).state,
                          State.STALE)
