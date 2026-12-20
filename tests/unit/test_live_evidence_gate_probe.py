import tempfile
import unittest
from pathlib import Path

from tools.live_evidence_gate_probe import BASE, signal
from tools.runtime_receipts_probe import fixture


class EvidenceGateControls(unittest.TestCase):
    def test_raw_preview_cannot_see_interpolated_change(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            fixture(root / "a", {"green.ini": BASE})
            fixture(root / "b", {"green.ini": BASE.replace("tone = green", "tone = blue")})
            self.assertEqual(signal(root / "a", root / "b", "info", {}, False), "unchanged")

    def test_unknown_override_not_treated_as_matching(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            fixture(root / "a", {})
            fixture(root / "b", {})
            self.assertEqual(signal(root / "a", root / "b", "alert", {}, True), "unknown")
