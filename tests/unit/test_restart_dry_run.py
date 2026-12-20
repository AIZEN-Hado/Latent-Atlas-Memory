import tempfile
import unittest
from pathlib import Path

from tools.restart_dry_run import encoded, fixtures, pack, packets, run


class RestartHarnessContract(unittest.TestCase):
    def test_packet_budget_is_serialized_utf8_including_array_overhead(self):
        mark = {"note": "é" * 50}
        self.assertEqual(pack([mark], "task", budget=len(encoded([mark])))["hints"], [mark])
        self.assertEqual(pack([mark], "task", budget=len(encoded([mark])) - 1)["hints"], [])
        with self.assertRaises(ValueError):
            pack([], "task", budget=1)

    def test_permissions_and_version_change(self):
        case = next(c for c in fixtures() if c.name == "changed-input-0")
        with tempfile.TemporaryDirectory() as temp:
            result = packets(case, Path(temp) / "repo.sqlite")
        self.assertEqual(result["exact-scope"]["hints"], [])
        self.assertEqual(len(result["flat-lexical"]["hints"]), 1)
        self.assertNotIn("PRIVATE_MARKER", str(result))

    def test_full_paired_dry_run(self):
        results = run()
        self.assertEqual(len(results), 36)
        self.assertTrue(all(x["memory_bytes"] <= 768 for x in results))
        self.assertTrue(all(x["passed"] for x in results if x["arm"] == "exact-scope"))
        self.assertTrue(any(not x["passed"] for x in results if x["arm"] == "flat-lexical"))
