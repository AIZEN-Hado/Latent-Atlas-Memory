import unittest

from tools.click_scope_diagnostic import Receipt, digest, route


class ClickScopeDiagnostic(unittest.TestCase):
    def test_route_preserves_broad_when_possible(self):
        self.assertEqual(route("revision-guarded", ("a", "b"), True, None, "", ""), (("a", "b"), 3))

    def test_stale_clean_receipt_does_not_authorize_routing(self):
        self.assertEqual(route("revision-guarded", ("a", "b"), False, Receipt(digest("old"), True),
                               "not old", "also different"), (("a",), 2))
