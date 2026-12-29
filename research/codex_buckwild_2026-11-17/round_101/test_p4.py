import datetime as dt
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
import p4

class P4Tests(unittest.TestCase):
    def setUp(self):
        self.start=dt.datetime(2026,11,29,21,25,tzinfo=dt.timezone.utc)
        self.row=dict(league='nfl',event_id='123',start_utc=self.start.isoformat(),ticker='T',kalshi_event='E',market='PROP:player_receptions',player='A',line=3,no_ask=.94,no_ask_size=4,fetched_at=(self.start-dt.timedelta(minutes=15)).isoformat())
    def sel(self,rows): return p4.select(rows,'123',self.start)
    def test_last_quote_before_filters_and_kickoff(self):
        old=dict(self.row,fetched_at=(self.start-dt.timedelta(hours=1)).isoformat())
        new=dict(self.row,no_ask=.99)
        late=dict(self.row,fetched_at=self.start.isoformat())
        got,excluded=self.sel([old,new,late]); self.assertEqual(got,[]); self.assertEqual(excluded['outside_band'],1)
    def test_boundaries_and_ties(self):
        for price,expected in ((.9,1),(.9799,1),(.98,0)):
            self.assertEqual(len(self.sel([dict(self.row,no_ask=price)])[0]),expected)
        self.assertEqual(self.sel([self.row,dict(self.row,no_ask=.95)])[1]['ambiguous_last_quote'],1)
        self.assertEqual(len(self.sel([self.row,self.row])[0]),1)
        self.assertEqual(len(self.sel([dict(self.row,fetched_at=(self.start-dt.timedelta(hours=6)).isoformat())])[0]),1)
        self.assertEqual(len(self.sel([dict(self.row,fetched_at=(self.start-dt.timedelta(hours=6,seconds=1)).isoformat())])[0]),0)
    def test_size_retained_and_bad_time_rejected(self):
        a=self.sel([dict(self.row,no_ask_size=0)])[0]; self.assertEqual(a[0]['no_ask_size'],0)
        self.assertEqual(self.sel([dict(self.row,fetched_at='2026-11-29T20:00:00')])[0],[])
        self.assertEqual(self.sel([self.row,dict(self.row,start_utc='2026-11-29T21:30:00Z')])[0],[])
    def test_metrics_use_game_clusters_and_fees(self):
        rs=[dict(hit=1,ask=.9,game='a',start='2026-11-29T21:00:00Z'),dict(hit=0,ask=.9,game='b',start='2026-12-06T21:00:00Z')]
        m=p4.metrics(rs); self.assertAlmostEqual(m['avg_cost'],.9063); self.assertAlmostEqual(m['roi'],(1-1.8126)/1.8126)
        self.assertAlmostEqual(m['lcb90_hit_minus_cost'],.5-.9063-1.2815515655*.5); self.assertFalse(m['go'])
    def test_capture_integration_recorder_only(self):
        with tempfile.TemporaryDirectory() as t:
            d=Path(t); db=d/'db'; conn=sqlite3.connect(db)
            conn.execute('CREATE TABLE event_snapshot(league,event_id,start_utc)')
            conn.execute('INSERT INTO event_snapshot VALUES (?,?,?)',('nfl','123',self.start.isoformat()))
            cols=list(self.row)
            conn.execute('CREATE TABLE kalshi_ladder_snapshot('+','.join(x+' TEXT' for x in cols)+')')
            conn.execute('INSERT INTO kalshi_ladder_snapshot VALUES ('+','.join('?' for _ in cols)+')',[self.row[x] for x in cols]); conn.commit(); conn.close()
            before=self.start-dt.timedelta(minutes=10)
            x=p4.capture(db,d/'frozen',before,d/'pre')
            self.assertEqual(x['new_captures'],1); self.assertEqual(len(list((d/'pre').glob('*.json'))),1)
            self.assertEqual(len(json.loads(next((d/'pre').glob('*.json')).read_text())['legs']),1)
            y=p4.capture(db,d/'frozen',self.start+dt.timedelta(minutes=1),d/'pre')
            self.assertEqual(y['new_captures'],1); self.assertEqual(p4.capture(db,d/'frozen',self.start+dt.timedelta(minutes=2),d/'pre')['new_captures'],0)

    def test_no_early_grade_or_fetch(self):
        called=[]
        with self.assertRaises(RuntimeError): p4.grade(now=p4.GRADE_AFTER-dt.timedelta(seconds=1),fetch=lambda e:called.append(e))
        self.assertEqual(called,[])
    def test_unresolved_blocks_all_metrics_and_binary_settles(self):
        with tempfile.TemporaryDirectory() as t:
            d=Path(t); x={k:self.row[k] for k in ('ticker','kalshi_event','market','player','line','start_utc','fetched_at','no_ask','no_ask_size','event_id')}
            (d/'123.json').write_text(json.dumps(dict(game='123',start_utc=self.start.isoformat(),captured_at=(self.start+dt.timedelta(minutes=1)).isoformat(),legs=[x])))
            blocked=p4.grade(d,p4.GRADE_AFTER,lambda _: {'T':{'status':'settled','result':''}})
            self.assertEqual(blocked['status'],'BLOCKED'); self.assertIsNone(blocked['grade'])
            out=p4.grade(d,p4.GRADE_AFTER,lambda _: {'T':{'status':'finalized','result':'no'}})
            self.assertEqual(out['primary']['hits'],1); self.assertEqual(out['receptions_exploratory']['n'],1)
            self.assertEqual(out['legs'][0]['status'],'finalized'); self.assertEqual(out['legs'][0]['result'],'no')

if __name__=='__main__': unittest.main()
