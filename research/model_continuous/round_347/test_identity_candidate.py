"""Synthetic adversarial identity checks and replay of identity fields only."""
import copy
import csv
import gzip
import hashlib
import json
import unittest
from pathlib import Path
import identity_candidate as c

HERE = Path(__file__).resolve().parent
RECEIPT = HERE.parent / 'round_346/recovered_market_verification.json.gz'

class TestIdentityCandidate(unittest.TestCase):
    def setUp(self):
        self.row = {'home':'G Washington', 'away':'SE Louisiana', 'ticker':'KXNCAAMBGAME-26DEC01SELAGW-GW'}
        self.home = {'id':'45','location':'George Washington','displayName':'George Washington Revolutionaries','abbreviation':'GW'}
        self.away = {'id':'2545','location':'SE Louisiana','displayName':'SE Louisiana Lions','abbreviation':'SELA'}
        self.market = {'yes_sub_title':'George Washington', 'rules_primary':'If George Washington wins the Southeastern Louisiana vs George Washington game'}
    def check(self, expected, row=None, home=None, away=None, market=None):
        self.assertEqual(c.market_identity_reason(row or self.row, home or self.home, away or self.away, market or self.market), expected)
    def test_original_fails_candidate_accepts_exact(self):
        self.assertEqual(c.g.market_identity_reason(self.row,self.home,self.away,self.market), 'market_rule_unverified')
        self.check(None)
    def test_changed_away_identity_fails(self):
        for k,v in [('id','2546'), ('abbreviation','SLU'), ('location','South Louisiana')]:
            with self.subTest(field=k): self.check('market_rule_unverified', away=dict(self.away, **{k:v}))
    def test_wrong_ticker_fails(self):
        for t in ['KXNCAAMBGAME-26DEC01GWSELA-SELA','KXNCAAMBGAME-26DEC01SELAGW-SELA','KXNCAAMBGAME-26DEC01SELAXX-GW']:
            with self.subTest(ticker=t): self.check('market_rule_unverified', row=dict(self.row,ticker=t))
    def test_wrong_home_subtitle_fails(self):
        self.check('market_team_unverified',market=dict(self.market,yes_sub_title='SE Louisiana'))
    def test_wrong_rule_fails(self):
        for rule in ['When George Washington wins the Southeastern Louisiana game', 'If George Washington wins the Louisiana game', 'If George Washington wins the NotSoutheastern Louisiana game', 'If George Washington wins the Southeastern Louisianan game']:
            with self.subTest(rule=rule): self.check('market_rule_unverified', market=dict(self.market,rules_primary=rule))
    def test_original_success_and_original_failures_preserved(self):
        market=dict(self.market,rules_primary='If George Washington wins the SE Louisiana vs George Washington game')
        self.assertIsNone(c.g.market_identity_reason(self.row,self.home,self.away,market))
        self.check(None,market=market)
        self.check('market_team_unverified',market=dict(market,yes_sub_title='Another Team'))
    def test_saved_identity_only(self):
        with gzip.open(RECEIPT, 'rt') as f:
            obj=json.load(f)
        hits=[r for r in obj['receipts'] if r['game_id']=='401911213']
        self.assertEqual(len(hits),1)
        rec=hits[0]
        row={k:rec['frozen_row'].get(k) for k in ('game_id','home','away','ticker')}
        competitors=rec['summary']['header']['competitions'][0]['competitors']
        teams={v['homeAway']:v['team'] for v in competitors}
        market={k:rec['market'].get(k) for k in ('yes_sub_title','rules_primary')}
        self.assertEqual(c.g.market_identity_reason(row,teams['home'],teams['away'],market),'market_rule_unverified')
        self.assertIsNone(c.market_identity_reason(row,teams['home'],teams['away'],market))

if __name__ == '__main__': unittest.main(verbosity=2)
