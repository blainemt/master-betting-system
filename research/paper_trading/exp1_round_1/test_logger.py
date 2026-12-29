import importlib.util
import json
import sqlite3
import tempfile
import unittest
from contextlib import nullcontext
from pathlib import Path

SPEC=importlib.util.spec_from_file_location('paper_logger',Path(__file__).with_name('logger.py'))
logger=importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(logger)


class LoggerTests(unittest.TestCase):
    def candidate(self, **changes):
        c=dict(ticker='KXNBAREB-26NOV04ABCDEF-ABCPLAYER-4',sports_event_id='123',league='nba',
            market='PROP:player_rebounds',player='Example Player',strike=3.5,selection='over',side='yes',
            ask=.70,bid=.68,depth=10.,captured_at='2026-11-04T20:00:00+00:00',
            start_utc='2026-11-05T01:00:00+00:00',status='active')
        return dict(c,**changes)

    def quotes(self):
        return [dict(source=book,event_id='123',market='PROP:player_rebounds',player='Example Player',
            selection=side,line=3.5,price=-400 if side=='over' else 300,
            fetched_at='2026-11-04T19:59:00+00:00')
            for book in ['Pinnacle','FanDuel'] for side in ['over','under']]

    def test_backward_exact_strike_and_coherent_pair(self):
        c=self.candidate();q=self.quotes();at=logger.stamp(c['captured_at'])
        p,used,error=logger.reference(c,q,at)
        self.assertIsNone(error);self.assertAlmostEqual(p,.8/1.05);self.assertEqual(len(used),4)
        future=[dict(r,fetched_at='2026-11-04T20:00:01+00:00') for r in q]
        self.assertIsNone(logger.reference(c,future,at)[0])
        stale=[dict(r,fetched_at='2026-11-04T19:54:59+00:00') for r in q]
        self.assertIsNone(logger.reference(c,stale,at)[0])
        split=[dict(r,fetched_at='2026-11-04T19:58:59+00:00') if r['selection']=='under' else r for r in q]
        self.assertIsNone(logger.reference(c,split,at)[0])
        self.assertIsNone(logger.reference(self.candidate(strike=4.),q,at)[0])

    def test_reference_is_never_our_model(self):
        r=logger.observe(self.candidate(ask=.6,bid=.59),self.quotes(),'2026-11-04T20:00:00+00:00')
        self.assertTrue(r['price_opportunity']);self.assertFalse(r['admission'])
        self.assertIsNone(r['own_certified_probability']);self.assertFalse(r['actual_fill'])
        self.assertEqual(r['real_allocation_dollars'],0)
        self.assertTrue(r['is_replay'])
        self.assertNotEqual(r['recorded_at'],r['decision_at'])

    def test_abstain_on_missing_depth_total_over_stale_or_future(self):
        for changes,reason in [({'depth':None},'missing_or_subcontract_depth'),
            ({'market':'TOTAL'},'uncertified_nba_total_over'),
            ({'captured_at':'2026-11-04T20:00:01+00:00'},'native_snapshot_stale_or_future'),
            ({'start_utc':'2026-11-04T20:00:00+00:00'},'game_started_requires_separate_live_rule')]:
            r=logger.observe(self.candidate(**changes),self.quotes(),'2026-11-04T20:00:00+00:00')
            self.assertIn(reason,r['reasons']);self.assertFalse(r['admission'])

    def test_append_only_idempotence(self):
        with nullcontext(tempfile.mkdtemp(prefix='exp1_paper_test_')) as tmp:
            p=Path(tmp)/'paper.jsonl';rows=[{'event_id':'a','value':1}]
            self.assertEqual(logger.append_events(p,rows),1);before=p.read_bytes()
            self.assertEqual(logger.append_events(p,rows),0);self.assertEqual(p.read_bytes(),before)
            self.assertEqual(logger.append_events(p,[{'event_id':'b','value':2}]),1)
            self.assertTrue(p.read_bytes().startswith(before))

    def test_conflicting_book_pair_is_rejected(self):
        q=self.quotes();q.append(dict(q[0],price=-500))
        self.assertIsNone(logger.reference(self.candidate(),q,logger.stamp('2026-11-04T20:00:00+00:00'))[0])

    def test_fee_and_odds(self):
        self.assertAlmostEqual(logger.fee(.5),.0175)
        self.assertAlmostEqual(logger.implied(-400),.8)
        for bad in [0,50,float('inf')]:
            with self.assertRaises(ValueError):logger.implied(bad)
        with self.assertRaises(ValueError):logger.stamp('2026-11-04T20:00:00')

    def test_sqlite_connection_is_readonly(self):
        with nullcontext(tempfile.mkdtemp(prefix='exp1_paper_test_')) as tmp:
            p=Path(tmp)/'source.db'
            with sqlite3.connect(p) as db:db.execute('create table source(id integer)')
            with logger.readonly(p) as db:
                with self.assertRaises(sqlite3.OperationalError):db.execute('insert into source values (1)')

    def test_grading_preserves_pending_and_does_not_invent_fills(self):
        with nullcontext(tempfile.mkdtemp(prefix='exp1_paper_test_')) as tmp:
            folder=Path(tmp);dbpath=folder/'master.db';ledger=folder/'ledger.jsonl'
            with sqlite3.connect(dbpath) as db:
                db.execute('create table forecasts(event_id text,player text,market text,status text,actual real,graded_at text)')
                db.execute('create table events(event_id text,completed integer,updated_at text,home_score integer,away_score integer)')
                db.executemany('insert into forecasts values (?,?,?,?,?,?)',[
                    ('123','Example Player','player_rebounds','graded',5.,'2026-11-05T04:00:00+00:00'),
                    ('456','Example Player','player_rebounds','graded',0.,'2026-11-05T04:00:00+00:00'),
                    ('789','Example Player','player_rebounds','graded',5.,'2026-11-06T04:00:00+00:00')])
            records=[]
            for eid in ['123','456','789']:
                c=self.candidate(sports_event_id=eid,ask=.6,bid=.59,ticker='TICKER-'+eid)
                q=[dict(r,event_id=eid) for r in self.quotes()]
                records.append(logger.observe(c,q,'2026-11-04T20:00:00+00:00'))
            logger.append_events(ledger,records);before=ledger.read_bytes()
            results=logger.grade_observations(ledger,dbpath,'2026-11-05T05:00:00+00:00')
            self.assertEqual(len(results),1);self.assertEqual(results[0]['settlement_value'],1)
            self.assertFalse(results[0]['actual_fill']);self.assertEqual(ledger.read_bytes(),before)


if __name__=='__main__':unittest.main()
