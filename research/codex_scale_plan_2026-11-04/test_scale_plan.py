"""Safety, accounting and temporal tests for the actual failure modes."""
import ast
import copy
import unittest
from common import cost, fee, HERE, ROOT, load, protected, wilson
from paper_live_rebounds import decide, eligibility, RULE, score_players
from ground_truth import value

def sample():
    return dict(game='401999999',player='42',family='reb',threshold=6,need=1,p=.95,elapsed=36,remaining=12,margin=5,
        on_floor=True,starter=True,lineup_valid=True,fouls=2,prior_games=12,team_starters=4,
        model_version='nba-pbp-state-2026-11-03-v1',rule_id=RULE,
        decision_at='2026-11-04T23:00:05Z',state_observed_at='2026-11-04T23:00:03Z',
        quote=dict(game='401999999',player='42',threshold=6,side='yes',ticker='KXNBAREB-26NOV04TEST-PLAYER-6',
                   ask=.88,bid=.87,ask_size=50,status='active',fetched_at='2026-11-04T23:00:04Z'))

class Tests(unittest.TestCase):
    def test_fees_and_scalar(self):
        self.assertAlmostEqual(cost(.9),.9063)
        self.assertAlmostEqual(cost(.50),.5175)
        self.assertAlmostEqual(cost(.95,10),9.5333)
        self.assertAlmostEqual(value(dict(status='finalized',result='scalar',settlement_value_dollars='.3'),'no'),.7)
        self.assertIsNone(value(dict(status='active',result='yes')))

    def test_state_and_quote_gates(self):
        r=sample();seen=set();d=decide(r,seen)
        self.assertEqual(d['action'],'paper_intent');self.assertFalse(d['assumed_filled']);self.assertFalse(d['order_ready'])
        self.assertEqual(decide(r,seen)['action'],'skip')
        for change in [dict(elapsed=35),dict(on_floor=False),dict(need=0),dict(margin=15),dict(fouls=4),dict(prior_games=4),dict(p=.99)]:
            self.assertTrue(eligibility(dict(r,**change)))

    def test_future_stale_identity_missing_size(self):
        for q in [dict(fetched_at='2026-11-04T23:00:06Z'),dict(fetched_at='2026-11-04T22:59:00Z'),dict(game='wrong'),dict(ask_size=0),dict(ask=.99),dict(status='closed'),dict(ticker='KXNBAREB-26NOV04TEST-PLAYER-10')]:
            r=sample();r['quote'].update(q);self.assertEqual(decide(r,set())['action'],'skip')
        r=sample();r.pop('quote');seen=set();self.assertEqual(decide(r,seen)['action'],'skip')
        self.assertIn(r['game'],seen)
        self.assertEqual(decide(sample(),seen)['action'],'skip')

    def test_no_outcome_leakage(self):
        a=sample();b=dict(a,hit=0,actual=0,result='loss',final_stats={'reb':0})
        x=decide(a,set());y=decide(b,set())
        for k in ['id','action','hypothetical_contracts','hypothetical_roi']:self.assertEqual(x[k],y[k])

    def test_current_cash_does_not_force_a_bet(self):
        d=decide(sample(),set(),bankroll=.8936)
        self.assertEqual(d['action'],'skip');self.assertIn('risk_budget_below_one_contract',d['reasons'])

    def test_frozen_model_scores_current_features(self):
        row=dict(sample(),rates=[.5,.2,.12,.06],minutes=27,share=.75,team_margin=5,pace=101,
                 bench_duration=0,prior_minutes=32,recent_minutes=4,period=4)
        scored=list(score_players([row]))[0]
        self.assertTrue(0<=scored['p']<=1)
        self.assertEqual(scored['family'],'reb')

    def test_archive_accounting_and_protection(self):
        tickets=load('kalshi_tickets.json');totals=load('kalshi_totals.json')
        self.assertEqual(len(tickets),61);self.assertEqual(totals['reconciled_settled'],61)
        self.assertAlmostEqual(sum(t['pnl'] for t in tickets),totals['pnl'])
        self.assertAlmostEqual(totals['outlay'],156.4872)
        self.assertAlmostEqual(totals['proceeds'],35.159)
        self.assertTrue(all(t['parent_legs_match'] is not False for t in tickets))
        before=load('protected_before.json');after=protected()
        # Other Codex runs render list Markdown concurrently. Record those
        # changes separately; the immutable real-bet/slip inputs must match.
        immutable={p:h for p,h in before.items() if p.startswith(('data/real_bets/','research/dabble_tracking/slips/'))}
        self.assertEqual({p:after.get(p) for p in immutable},immutable)

    def test_paper_has_no_execution_or_network_imports(self):
        tree=ast.parse((HERE/'paper_live_rebounds.py').read_text())
        forbidden=['requests','urllib','httpx','socket','subprocess','app','place_live','kalshi_client']
        names=[n.module for n in ast.walk(tree) if isinstance(n,ast.ImportFrom)]+[a.name for n in ast.walk(tree) if isinstance(n,ast.Import) for a in n.names]
        self.assertFalse(any(any(s in (n or '') for s in forbidden) for n in names))

    def test_wilson_live_floor(self):
        lo,hi=wilson(160,165);self.assertGreater(lo,.93);self.assertLess(lo,.94)

if __name__=='__main__':unittest.main()
