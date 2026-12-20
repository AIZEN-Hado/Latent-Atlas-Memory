import tempfile
import unittest
from pathlib import Path

from tools.runtime_receipts_probe import OVERRIDE, capture, stale


class RuntimeReceiptControls(unittest.TestCase):
    def test_changed_observed_files_invalidate_receipt(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "active").write_text("red")
            receipt = capture(root, "alert", {}, {"reads": ["active"], "passed": True})
            (root / "other").write_text("new")
            self.assertFalse(stale(receipt, root, {}, include_env=True))
            (root / "active").write_text("blue")
            self.assertTrue(stale(receipt, root, {}, include_env=True))

    def test_read_trace_alone_misses_environment_change(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            receipt = capture(root, "alert", {}, {"reads": [], "passed": True})
            environment = {OVERRIDE: "blue.ini"}
            self.assertFalse(stale(receipt, root, environment, include_env=False))
            self.assertTrue(stale(receipt, root, environment, include_env=True))
