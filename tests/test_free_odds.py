import os
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch
import app

class FreeOddsTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old = app.DB
        app.DB = self.tmp.name + '/test.db'
        app.init()
        self.now = datetime.now(timezone.utc)
        self.start = (self.now + timedelta(hours=1)).isoformat()
        with app.db() as c:
            c.execute("INSERT INTO events(event_id,league,start_utc,completed,state) VALUES('g','nba',?,0,'pre')", (self.start,))
            c.execute("INSERT INTO receipts VALUES(1,'https://site.api.espn.com/scoreboard',?,'hash',10)", (self.now.isoformat(),))
    def tearDown(self):
        app.DB = self.old
        self.tmp.cleanup()
    def quotes(self):
        with app.db() as c:
            for market, sides, lines in [('ML',['home','away'],[None,None]),('SPREAD',['home','away'],[-3.5,3.5]),('TOTAL',['over','under'],[220.5,220.5])]:
                for side,line in zip(sides,lines):
                    app.add_quote(c,'g','nba','DraftKings',market,side,line,-110,self.now.isoformat(),self.start,1)
    def test_complete_and_stale(self):
        self.quotes()
        with app.db() as c:
            self.assertFalse(app.free_lines_missing(c,'g',self.now))
            self.assertEqual(app.free_lines_missing(c,'g',self.now+timedelta(days=1)), {'ML','SPREAD','TOTAL'})
            c.execute("UPDATE quotes SET line=221.5 WHERE selection='under'")
            self.assertEqual(app.free_lines_missing(c,'g',self.now), {'TOTAL'})
    def test_paid_receipts_do_not_count_as_free(self):
        self.quotes()
        with app.db() as c:
            c.execute("UPDATE receipts SET source_url='https://api.the-odds-api.com/v4/odds'")
            self.assertEqual(app.free_lines_missing(c,'g',self.now), {'ML','SPREAD','TOTAL'})

    def test_policy_modes_no_network(self):
        self.quotes()
        with patch.dict(os.environ, {'ODDS_API_KEY':'test-only','ODDS_API_AUTO':'fallback'}), patch('app.refresh_oddsapi') as paid, patch('app.urllib.request.urlopen',side_effect=AssertionError('network forbidden')):
            self.assertEqual(app.odds_policy('nba'),'free lines covered')
            paid.assert_not_called()
            with patch.dict(os.environ, {'ODDS_API_AUTO':'off'}):
                self.assertEqual(app.odds_policy('nba',manual=True),'disabled')
            with patch.dict(os.environ, {'ODDS_API_AUTO':'on'}):
                app.odds_policy('nba',manual=True)
                paid.assert_called_once()
            paid.reset_mock()
            with app.db() as c: c.execute("DELETE FROM quotes WHERE market='TOTAL'")
            app.odds_policy('nba',manual=True)
            paid.assert_called_once()
    def test_refresh_preserves_reported_book_receipt(self):
        fixture={'events':[{'id':'g','date':self.start,'competitions':[{'competitors':[{'homeAway':side,'team':{'displayName':side}} for side in ('home','away')], 'status':{'type':{'state':'pre','shortDetail':'Scheduled','completed':False}},'odds':[{'provider':{'name':'DraftKings'},'moneyline':{'home':{'current':{'odds':'-120'}},'away':{'current':{'odds':'+100'}}}}]}]}]}
        with patch('app.fetch',return_value=(fixture,1,self.now.isoformat())), patch('app.refresh_kalshi'), patch('app.refresh_oddsapi') as paid:
            app.refresh('nba',force=True)
            paid.assert_not_called()
        with app.db() as c:
            rows=c.execute('SELECT book,receipt_id,price FROM quotes').fetchall()
            self.assertTrue(rows)
            self.assertTrue(all(r['book']=='DraftKings' and r['receipt_id']==1 for r in rows))
