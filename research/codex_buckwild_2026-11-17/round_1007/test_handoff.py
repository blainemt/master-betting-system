#!/usr/bin/env python3
"""Invented-data gate exercise only; no files, network, or real cohort access."""
import copy
import math
import unittest
from datetime import datetime, timezone, timedelta

EMBARGO = datetime(2026, 12, 3, 20, 0, tzinfo=timezone.utc)


def fixture_assessment(now, rows, results, rules_verified):
    """Toy contract: completeness before scoring, synthetic rules/fees only.

    This is not a production grader: input custody, rules authentication, native
    finality and fee verification are not implemented. A caller-provided flag is
    not proof of anything. Do not pass real data.
    """
    if now.tzinfo is None or now.utcoffset() is None or now < EMBARGO:
        raise ValueError('embargo or invalid clock')
    if rules_verified is not True:
        raise ValueError('rules not verified')
    if not rows:
        raise ValueError('empty cohort')
    games, tickers = set(), set()
    for row in rows:
        game, ticker = row['game'], row['ticker']
        if not game or not ticker or game in games or ticker in tickers:
            raise ValueError('identity or duplicate')
        games.add(game)
        tickers.add(ticker)
        if any(not isinstance(row[k], (int, float)) or isinstance(row[k], bool)
               or not math.isfinite(row[k]) or not 0 < row[k] < 1
               for k in ('p', 'ask')):
            raise ValueError('invalid probability')
    if set(results) != tickers:
        raise ValueError('incomplete or extra markets')
    for result in results.values():
        if result['status'] != 'final' or result['value'] not in ('yes', 'no', 'scalar'):
            raise ValueError('unknown finality')
    binary = [(r, 1 if results[r['ticker']]['value'] == 'yes' else 0)
              for r in rows if results[r['ticker']]['value'] != 'scalar']
    out = {'selected': len(rows), 'binary': len(binary),
           'scalar': len(rows) - len(binary), 'eligible_for_promotion': False}
    if not binary:
        return out
    def loss(p, y):
        return -(y * math.log(p) + (1-y) * math.log1p(-p))
    n = len(binary)
    out.update(hit_rate=sum(y for _, y in binary)/n,
               model_log_loss=sum(loss(r['p'], y) for r, y in binary)/n,
               ask_log_loss=sum(loss(r['ask'], y) for r, y in binary)/n,
               model_brier=sum((r['p']-y)**2 for r, y in binary)/n,
               ask_brier=sum((r['ask']-y)**2 for r, y in binary)/n)
    # R790 candidate definition, purely illustrative fee inputs; no ROI claim.
    out['candidates'] = sum(r['p'] - r['ask'] >= .05 for r, _ in binary)
    return out


class GateTests(unittest.TestCase):
    def setUp(self):
        self.after = EMBARGO + timedelta(seconds=1)
        self.rows = [{'game':'invented-game-A','ticker':'invented-A','p':.7,'ask':.5},
                     {'game':'invented-game-B','ticker':'invented-B','p':.4,'ask':.6}]
        self.results = {'invented-A':{'status':'final','value':'yes'},
                        'invented-B':{'status':'final','value':'no'}}
    def run_assessment(self):
        return fixture_assessment(self.after, self.rows, self.results, True)
    def test_before_embargo(self):
        with self.assertRaises(ValueError): fixture_assessment(EMBARGO-timedelta(microseconds=1), self.rows, self.results, True)
    def test_real_clock_if_before_embargo(self):
        if datetime.now(timezone.utc) < EMBARGO:
            with self.assertRaises(ValueError): fixture_assessment(datetime.now(timezone.utc), self.rows, self.results, True)
    def test_naive_clock(self):
        with self.assertRaises(ValueError): fixture_assessment(datetime(2027,1,1), self.rows, self.results, True)
    def test_exact_embargo_allowed_in_toy_only(self):
        self.assertEqual(fixture_assessment(EMBARGO, self.rows, self.results, True)['binary'], 2)
    def test_rules_unknown(self):
        with self.assertRaises(ValueError): fixture_assessment(self.after, self.rows, self.results, False)
    def test_missing_or_extra_market(self):
        self.results.pop('invented-A')
        with self.assertRaises(ValueError): self.run_assessment()
        self.results['wrong']={'status':'final','value':'yes'}
        with self.assertRaises(ValueError): self.run_assessment()
    def test_unsettled_or_unknown_status(self):
        for status, value in [('open','yes'), ('final','unknown')]:
            self.results['invented-A']={'status':status,'value':value}
            with self.assertRaises(ValueError): self.run_assessment()
    def test_duplicate_game(self):
        self.rows[1]['game']=self.rows[0]['game']
        with self.assertRaises(ValueError): self.run_assessment()
    def test_duplicate_ticker(self):
        self.rows[1]['ticker']=self.rows[0]['ticker']
        with self.assertRaises(ValueError): self.run_assessment()
    def test_invalid_probabilities(self):
        for value in [0, 1, float('nan'), float('inf'), True]:
            rowcopy=copy.deepcopy(self.rows)
            rowcopy[0]['p']=value
            with self.assertRaises(ValueError): fixture_assessment(self.after, rowcopy, self.results, True)
    def test_scalar_disclosed_not_imputed(self):
        self.results['invented-B']['value']='scalar'
        score=self.run_assessment()
        self.assertEqual((score['selected'],score['binary'],score['scalar']), (2,1,1))
        self.assertAlmostEqual(score['model_log_loss'], -math.log(.7))
        self.assertFalse(score['eligible_for_promotion'])
    def test_fixture_arithmetic(self):
        score=self.run_assessment()
        self.assertEqual((score['binary'],score['hit_rate'],score['candidates']), (2,.5,1))
        self.assertAlmostEqual(score['model_log_loss'], (-math.log(.7)-math.log(.6))/2)
        self.assertAlmostEqual(score['ask_log_loss'], (-math.log(.5)-math.log(.4))/2)
        self.assertAlmostEqual(score['model_brier'], (.3**2+.4**2)/2)
        self.assertAlmostEqual(score['ask_brier'], (.5**2+.6**2)/2)

if __name__ == '__main__':
    unittest.main(verbosity=2)
