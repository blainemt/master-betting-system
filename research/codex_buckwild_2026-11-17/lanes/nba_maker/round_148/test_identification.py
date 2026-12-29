"""Synthetic logic checks only. No market files, settlement data or network.

These checks do not simulate Kalshi matching, determine actual fills, or
implement an economic grader. Trades and queue positions are stipulations.
"""
import unittest
from decimal import Decimal as D


def fee_stress(price):
    return D('0.07') * price * (D(1) - price)


def valid_passive(price, bid, ask):
    return D(0) < price < D(1) and bid < ask and price < ask and price <= (bid + ask) / 2


def status_from_snapshots(_quotes, _paper_bid):
    """Snapshot data alone cannot establish execution or complete non-execution."""
    return 'unknown'


def synthetic_fill(trade_volume, queue_ahead, own_size):
    """Assumes correct price, aggressor, arrival, queue, no cancellations and size."""
    return min(own_size, max(D(0), trade_volume - queue_ahead))


class IdentificationTests(unittest.TestCase):
    def test_indistinguishable_snapshots_can_hide_fill(self):
        # Both retained snapshots have bid 49c, ask 51c. The imaginary
        # arrival is at 49c, and the two snapshots show no ask-through.
        snapshots = [(0, D('.49'), D('.51')), (10, D('.49'), D('.51'))]
        limit = D('.49')
        self.assertFalse(any(ask < limit for _, _, ask in snapshots))
        self.assertEqual(status_from_snapshots(snapshots, limit), 'unknown')
        # Between polls, a stipulated seller-initiated trade executes one
        # contract after the previously displayed queue ahead cancels. In a second
        # admissible history, no trade
        # occurs. The displayed book can be replenished before the next snapshot.
        # The snapshots are from the observed no-order market; the hypothetical
        # order could itself alter the counterfactual book. The endpoints alone
        # cannot distinguish these histories.
        self.assertEqual(synthetic_fill(D(1), D(0), D(1)), D(1))
        self.assertEqual(synthetic_fill(D(0), D(0), D(1)), D(0))

    def test_same_trade_different_queue_different_fill(self):
        self.assertEqual(synthetic_fill(D(1), D(0), D(1)), D(1))
        self.assertEqual(synthetic_fill(D(1), D(2), D(1)), D(0))

    def test_through_or_missing_observation_never_proves_status(self):
        self.assertEqual(status_from_snapshots([(0,D('.49'),D('.51')),(10,D('.45'),D('.48'))], D('.49')), 'unknown')
        self.assertEqual(status_from_snapshots([(0,D('.49'),D('.51')),(10,None,None)], D('.49')), 'unknown')

    def test_stress_and_price_eligibility(self):
        bid, ask = D('.49'), D('.51')
        price = D('.49')
        self.assertEqual(price + fee_stress(price), D('.507493'))
        self.assertTrue(valid_passive(price + D('.01'), bid, ask))
        self.assertFalse(valid_passive(price + D('.02'), bid, ask))
        self.assertEqual(D('.50') + fee_stress(D('.50')), D('.517500'))


if __name__ == '__main__':
    unittest.main(verbosity=2)
