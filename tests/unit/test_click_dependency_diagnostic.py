import unittest

from tools.click_dependency_diagnostic import footprint, graph, reachable, route, signature


class DependencyDiagnostic(unittest.TestCase):
    def test_direct_relative_import_links_the_formatter_to_its_helper(self):
        src = {"formatting": "from ._compat import helper as visible\ndef via(x):\n    return visible(x)\n",
               "_compat": "def helper(x):\n    return x\n"}
        self.assertEqual(reachable(graph(src), ("formatting", "via")),
                         {("formatting", "via"), ("_compat", "helper")})

    def test_ast_ignores_supported_cosmetic_change(self):
        a = {"formatting": "def f(x):\n    return (x)\n", "_compat": ""}
        b = {"formatting": "def f(x):\n    return x\n", "_compat": ""}
        self.assertEqual(footprint(a, b, True), set())
        self.assertEqual(footprint(a, b, False), {("formatting", "f")})

    def test_stale_receipt_disables_dependency_scoring(self):
        a = {"formatting": "", "_compat": ""}
        b = {"formatting": "", "_compat": "def helper():\n    return 1\n"}
        self.assertEqual(route("dependency", ("first", "second"), b, a, signature(a), False),
                         (("first",), 2))
