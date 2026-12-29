"""Audit invariants for selected probabilities and contemporaneous quotes."""
import json
import sqlite3
import unittest
from collections import Counter

from research.megaparlay.offered_selection import choose, first_packets, load_quotes


def candidate(pid='1', **kw):
    return dict(dict(sport='nba', gid='game', pid=pid, date='2026-11-01', stat='rebounds',
        side='over', venue='Kalshi', kind='captured', risk='stable', p=.95, p_logged=.96,
        price=.90, line=1.5, mean=6., y=1, actual=6,
        packet='list:1', issued='2026-11-01T18:00:00Z'), **kw)


class OfferedSelectionTest(unittest.TestCase):
    def test_price_and_probability_objectives_differ_without_outcome_access(self):
        rows = [candidate(), candidate('2', p=.91, p_logged=.92, price=.80)]
        self.assertEqual(choose(rows, 'challenger_max_p')['pid'], '1')
        self.assertEqual(choose(rows, 'challenger_max_log_edge')['pid'], '2')
        for r in rows:
            r.update(y=1-r['y'], actual=-999)
        self.assertEqual(choose(rows, 'challenger_max_log_edge')['pid'], '2')
        rows.reverse()
        self.assertEqual(choose(rows, 'challenger_max_log_edge')['pid'], '2')

    def test_first_packet_frozen_before_policy_and_no_clock_pooling(self):
        early = candidate(p=.70, packet='list:7')
        later = candidate('2', packet='list:7', issued='2026-11-01T19:00:00Z')
        packets = first_packets([later, early])
        self.assertEqual(len(packets), 1)
        self.assertEqual(packets[0], [early])
        self.assertIsNone(choose(packets[0], 'challenger_max_p'))
        self.assertIsNotNone(choose([later], 'challenger_max_p'))

    def test_market_sanity_and_prior_low_rung_rule_apply_before_selection(self):
        expensive = candidate(price=.94)
        disagreement = candidate('2', price=.50)
        stable = candidate('3', price=.85)
        self.assertIsNone(choose([expensive], 'challenger_guarded_log_edge'))
        self.assertIsNone(choose([disagreement], 'challenger_guarded_log_edge'))
        self.assertEqual(choose([expensive, disagreement, stable], 'challenger_guarded_log_edge')['pid'], '3')
        self.assertIsNone(choose([candidate(side='under')], 'challenger_stable_low_rung'))

    def test_dabble_probability_selection_never_assigns_an_individual_price(self):
        row = candidate(venue='Dabble', price=None)
        self.assertEqual(choose([row], 'challenger_max_p'), row)
        self.assertIsNone(choose([row], 'challenger_max_log_edge'))

    def test_missing_prices_changed_forecasts_future_clocks_and_receipts_reject(self):
        db = sqlite3.connect(':memory:')
        db.execute('CREATE TABLE list_snapshots(id INTEGER, created_at TEXT, rows_json TEXT)')
        db.execute('CREATE TABLE pick_log(id INTEGER, league TEXT, venue TEXT, selection TEXT, line REAL, '
                   'model_prob REAL, venue_price REAL, shown_at TEXT, ranking_source TEXT)')
        raw = dict(league='nba', venue='Kalshi', selection='over', line=1.5, model_prob=.96,
                   venue_price=.90, frozen_at='2026-11-01T18:00:00Z')
        cap = dict(candidate(), source='list_snapshot', source_id='list:1:0',
                   shown_at=raw['frozen_at'], start_utc='2026-11-02T01:00:00Z')
        for mutate, reason in ((dict(venue_price=None), 'no_exact_binary_price'),
                               (dict(model_prob=.80), 'changed_or_missing_incumbent_probability'),
                               (dict(frozen_at='2026-11-02T02:00:00Z'), 'invalid_or_changed_clock')):
            db.execute('DELETE FROM list_snapshots')
            db.execute('INSERT INTO list_snapshots VALUES (1, ?, ?)',
                       (raw['frozen_at'], json.dumps([dict(raw, **mutate)])))
            counts = Counter()
            self.assertEqual(load_quotes(db, [cap], counts), [])
            self.assertEqual(counts[reason], 1)
        db.execute('INSERT INTO pick_log VALUES (1, ?, ?, ?, ?, ?, ?, ?, ?)',
                   ('nba', 'Kalshi', 'over', 1.5, .96, .90, raw['frozen_at'], 'kalshi_api_fill'))
        counts = Counter()
        self.assertEqual(load_quotes(db, [dict(cap, source='pick_log', source_id='1')], counts), [])
        self.assertEqual(counts['backfilled_execution_record'], 1)
        db.close()


if __name__ == '__main__':
    unittest.main()
