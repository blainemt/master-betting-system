import json
import math
import sqlite3
import tempfile
import unittest
from datetime import datetime,timedelta,timezone
from pathlib import Path
from unittest.mock import patch
from recorder.kalshi_alt import parse_market,match_event
from recorder.kalshi_alt_paper import candidates,in_window
from models.lab.kalshi_alt import fee,fair_probability,eligible,greedy,anchor,artifact
from recorder.http import Client

class KalshiAltTests(unittest.TestCase):
    def test_threshold_and_quotes(self):
        m=dict(ticker='t',yes_sub_title='Franz Wagner: 25+',floor_strike=24.5,yes_bid_dollars='0.41',yes_ask_dollars='0.44',no_bid=55,no_ask=59,yes_ask_size_fp='3.25',last_price=42)
        r=parse_market(m,'KXNBAPTS')
        self.assertEqual((r['threshold'],r['line'],r['floor_strike']),(25,24.5,24.5))
        self.assertEqual((r['yes_bid'],r['yes_ask'],r['no_bid'],r['no_ask']),(.41,.44,.55,.59))
        self.assertEqual(r['yes_ask_size'],3.25)
        self.assertEqual(r['market'],'PROP:player_points')
        self.assertIsNone(parse_market(dict(m,yes_sub_title='Franz Wagner'), 'KXNBAPTS'))
    def test_fee_gap(self):
        self.assertEqual(fee(.5),.02);self.assertEqual(fee(.01),.01)
        self.assertTrue(eligible(.55,.5));self.assertFalse(eligible(.549,.5))
        self.assertFalse(eligible(.8,.5,size=.5));self.assertFalse(eligible(.8,None))
    def test_nb_reproduces_anchor(self):
        for line,p,r in ((24.5,.53,8),(4.5,.41,3),(.5,.7,2)):
            got,sd=fair_probability('nba','PROP:player_points',line,line,p,r)
            self.assertAlmostEqual(got,p,places=9);self.assertGreater(sd,0)
        with self.assertRaises(ValueError):fair_probability('nba','PROP:player_points',20,24.5,.5)
    def test_normal_and_poisson_anchor(self):
        for league,market,main in [('nba','SPREAD',-5.5),('nba','TOTAL',220.5),('nhl','TOTAL',5.5)]:
            self.assertAlmostEqual(fair_probability(league,market,main,main,.54)[0],.54,places=9)
    def test_caps(self):
        legs=[dict(leg_key=str(i),event_id=str(i//3),player='P'+str(i//2),market='PROP:player_points',abs_edge=.2-i*.001) for i in range(50)]
        out=greedy(legs,16);self.assertEqual(len(out),16)
        self.assertEqual(len({l['player'] for l in out}),16)
        self.assertLessEqual(max(sum(x['event_id']==l['event_id'] for x in out) for l in out),2)
        self.assertEqual(greedy(legs[:3],6),[])
    def test_pregame(self):
        start=datetime(2026,10,21,23,tzinfo=timezone.utc)
        self.assertTrue(in_window(start,start-timedelta(minutes=60)))
        for delta in (-1,0,2,61):self.assertFalse(in_window(start,start-timedelta(minutes=delta)))
    def test_freeze_tag_and_no_late_quotes(self):
        now=datetime(2026,10,21,22,tzinfo=timezone.utc);stamp=(now-timedelta(seconds=30)).isoformat()
        e=dict(event_id='e',league='nba',start_utc=(now+timedelta(hours=1)).isoformat(),home='Orlando Magic',away='Atlanta Hawks')
        l=dict(event_id='e',ticker='t',market='TOTAL',player='',series='KXNBATOTAL',line=215.5,yes_ask=.4,no_ask=.8,yes_ask_size=3,no_ask_size=3,yes_bid_size=4,fetched_at=stamp)
        qs=[dict(book='Pinnacle',market='TOTAL',player='',selection=s,line=220.5,price=-110,fetched_at=stamp) for s in ('over','under')]
        cat=[dict(ticker='KXNBATOTAL',fee_type='quadratic',fee_multiplier=1)]
        out=candidates(e,[l],qs,now,{},cat)
        self.assertEqual(len(out),1);self.assertEqual(out[0]['venue'],'Kalshi')
        self.assertEqual(out[0]['venue_price'],.4);self.assertIn('anchor:Pinnacle',out[0]['flags'])
        self.assertEqual(out[0]['ranking_source'],'paper:kalshi_alt')
        self.assertEqual(candidates(e,[dict(l,fetched_at=(now+timedelta(seconds=1)).isoformat())],qs,now,{},cat),[])
    def test_anchor_pair_freshness_and_consensus(self):
        now=datetime(2026,10,21,22,tzinfo=timezone.utc)
        qs=[dict(book=b,market='TOTAL',player='',selection=s,line=220.5,price=-110,fetched_at=now.isoformat()) for b in ('A','B') for s in ('over','under')]
        self.assertEqual(anchor(qs,'TOTAL','','over',now),(220.5,.5,'multi-book median consensus'))
        self.assertIsNone(anchor(qs,'TOTAL','','over',now+timedelta(minutes=3)))
    def test_no_paid_or_blocked_hosts(self):
        c=Client(opener=lambda *a,**k:self.fail('network opened'))
        for url in ('https://api.the-odds-api.com/v4/sports','https://sportsbook.draftkings.com/test'):
            with self.assertRaises(ValueError):c._open(url)
    def test_artifact_hash(self):
        self.assertEqual(len(artifact()['sha256']),64)
    def test_prereg_verbatim(self):
        source=Path('/workspace/mb-pm/research/edge_lab/HYPOTHESES_PM.md')
        if source.exists():self.assertEqual(Path('research/edge_lab/PREREG_KALSHI_ALT.md').read_text(),source.read_text()[source.read_text().index('## Addendum A'):])
    def test_review_cost_weighting_and_stop_rule(self):
        from recorder.kalshi_alt_review import review
        rs=[dict(event_id=str(i),cost=.2 if i%2 else .8,net=.8 if i%2 else -.8,prob_clv=-.03,hit=bool(i%2)) for i in range(100)]
        card=review(rs)
        self.assertAlmostEqual(card['roi'],0)
        self.assertTrue(card['pause_new_entries']);self.assertIn('stop',card['status'])
    def test_close_is_venue_ask_not_last_trade(self):
        from recorder.storage import connect,insert
        from recorder.kalshi_alt_review import close_for
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'s.db';c=connect(p)
            for stamp,ask in [('2026-10-21T22:59:00+00:00',.6),('2026-10-21T23:01:00+00:00',.9)]:
                insert(c,'kalshi_ladder_snapshot',ticker='t',yes_ask=ask,last_price=.8,fetched_at=stamp,slot=stamp)
            c.commit();c.close()
            row=dict(flags=json.dumps(['kalshi-ticker:t','kalshi-side:yes']),venue_price=.5,start_utc='2026-10-21T23:00:00+00:00')
            result=close_for(row,p)
            self.assertEqual(result['close_ask'],.6);self.assertAlmostEqual(result['prob_clv'],.1)
    def test_append_only_storage(self):
        from recorder.storage import connect,insert
        c=connect(':memory:')
        insert(c,'kalshi_ladder_snapshot',ticker='t',fetched_at='now',slot='t')
        with self.assertRaises(sqlite3.IntegrityError):c.execute("UPDATE kalshi_ladder_snapshot SET yes_ask=.1")
        c.close()

    def test_synthetic_dispersion_fit(self):
        import numpy as np
        from scipy.stats import nbinom
        from models.lab.kalshi_alt import fit_dispersion
        rng=np.random.default_rng(20261021);n=20000;r=7.0
        means=rng.uniform(8,30,n);lines=np.floor(means)-.5
        probs=nbinom.sf(np.floor(lines),r,r/(r+means))
        actual=rng.negative_binomial(r,r/(r+means))
        self.assertAlmostEqual(fit_dispersion(actual,lines,probs),r,delta=.4)
    def test_main_recorder_prioritizes_and_freezes(self):
        from recorder.run import kalshi_cycle
        from recorder.storage import connect
        c=connect(':memory:');now=datetime(2026,10,21,22,tzinfo=timezone.utc)
        events=[dict(event_id='nba',league='nba',start_utc=(now+timedelta(minutes=65)).isoformat()),dict(event_id='nhl',league='nhl',start_utc=(now+timedelta(minutes=15,seconds=10)).isoformat())]
        jobs={(e['league'],'T-60m'):[e] for e in events};called=[]
        with patch('recorder.kalshi_alt.capture',side_effect=lambda src,lg,es:called.append(lg)),patch('recorder.kalshi_alt_paper.freeze',side_effect=lambda *args:called.append('freeze')),patch('recorder.kalshi_alt_review.capture_settlements'):
            kalshi_cycle(c,object(),events,now,jobs)
        self.assertEqual(called,['nhl','nba','freeze']);c.close()
    def test_historical_subset_and_candle_execution(self):
        from scripts.pm_alt.collect_alt import subset,migrate,store_candles
        games=[dict(league=lg,event_id=str(i),start_utc='2025-10-01T00:00:00Z') for lg in ('nba','nfl') for i in range(80)]
        self.assertEqual(subset(games),subset(list(reversed(games))))
        self.assertEqual(len(subset(games)),100)
        with tempfile.TemporaryDirectory() as d:
            c=migrate(Path(d)/'pm.db')
            candles=[dict(end_period_ts=t,yes_bid={'close_dollars':bid},yes_ask={'close_dollars':ask}) for t,bid,ask in [(900,'0.4','0.5'),(960,None,None),(1020,'0.5','0.6')]]
            store_candles(c,'t',candles,1000,60,'stamp')
            rows=c.execute('SELECT * FROM pm_alt_prices').fetchall()
            self.assertEqual(len(rows),1);self.assertEqual(rows[0]['yes_ask'],.5);self.assertEqual(rows[0]['fill_verified'],0)
            self.assertAlmostEqual(rows[0]['no_ask'],.6);c.close()

    def test_historical_decimal_strings(self):
        from scripts.pm_alt.collect_alt import close_price
        self.assertEqual(close_price({'yes_ask':{'close':'0.5600'}},'yes_ask'),.56)
        self.assertEqual(close_price({'yes_ask':{'close':56}},'yes_ask'),.56)
