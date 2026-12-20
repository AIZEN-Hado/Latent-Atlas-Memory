import unittest
from unittest.mock import Mock

from atlas.verify import Probe, verify_transfer


class TransferVerification(unittest.TestCase):
    def test_certified_counterexample_stops_early(self):
        full = Mock(return_value=True)
        self.assertFalse(verify_transfer(True, probe=lambda: Probe.COUNTEREXAMPLE,
                                         full_check=full).passed)
        full.assert_not_called()

    def test_cheap_positive_and_unknown_cannot_certify_a_result(self):
        for probe in (Probe.CLEAR, Probe.UNKNOWN):
            with self.subTest(probe=probe):
                full = Mock(return_value=False)
                result = verify_transfer(True, probe=lambda: probe, full_check=full)
                self.assertFalse(result.passed)
                self.assertEqual(result.stage, "full")
                full.assert_called_once_with()

    def test_learned_negative_and_abstention_are_not_vetoes(self):
        for advice in (False, None):
            with self.subTest(advice=advice):
                probe = Mock()
                self.assertTrue(verify_transfer(advice, probe=probe,
                                                full_check=lambda: True).passed)
                probe.assert_not_called()

    def test_callback_error_does_not_become_a_verdict(self):
        probe = Mock(side_effect=TimeoutError())
        full = Mock()
        with self.assertRaises(TimeoutError):
            verify_transfer(True, probe=probe, full_check=full)
        full.assert_not_called()

    def test_fail_closed_for_malformed_callback_values(self):
        with self.assertRaises(TypeError):
            verify_transfer(True, probe=lambda: "counterexample", full_check=lambda: True)
        with self.assertRaises(TypeError):
            verify_transfer(None, probe=Mock(), full_check=lambda: "false")
