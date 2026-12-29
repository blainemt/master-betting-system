"""Offline regression tests for the per-leg calibrated probability gate."""
import unittest
from unittest.mock import patch

from scripts.placer_gate import PlacerGateRefusal, assert_placeable


class PlacerGateAuditTests(unittest.TestCase):
    def setUp(self):
        # The gate must not make any Kalshi or other network calls.
        network = patch('socket.socket.connect', side_effect=AssertionError('network call'))
        network.start()
        self.addCleanup(network.stop)

    def test_refuses_probability_below_ask_plus_exact_fee(self):
        # C=1, P=$0.80: fee=$0.0112 and break-even is $0.8112.
        leg = {'ticker': 'TEST-EVENT-LEG', 'side': 'yes', 'cal_p': 0.81, 'ask': 0.80}
        with self.assertRaises(PlacerGateRefusal) as raised:
            assert_placeable([leg], log_refusals=False)
        verdict = raised.exception.result.failing_legs[0]
        self.assertAlmostEqual(verdict.fee, 0.0112)
        self.assertLess(verdict.p, verdict.ask + verdict.fee)

    def test_accepts_probability_above_fee_and_gate_margin(self):
        leg = {'ticker': 'TEST-EVENT-LEG', 'side': 'yes', 'cal_p': 0.83, 'ask': 0.80}
        result = assert_placeable([leg], log_refusals=False)
        self.assertTrue(result.allowed)
        self.assertAlmostEqual(result.legs[0].fee, 0.0112)
        self.assertGreater(result.legs[0].p, result.legs[0].threshold)


if __name__ == '__main__':
    unittest.main()
