import sqlite3
import unittest
from datetime import datetime,timezone
from unittest.mock import Mock
from recorder.storage import connect,insert
from recorder.news import transitions,measurements,trigger,in_window,capture
from recorder.http import Client

T='2026-10-21T18:00:00+00:00'
class NewsTests(unittest.TestCase):
 def setUp(self):self.c=connect(':memory:')
 def tearDown(self):self.c.close()
 def injury(self,s,t):
  insert(self.c,'injury_snapshot',source='test',league='nba',team='A',player='P',status=s,detail='',report_time='',fetched_at=t,slot=t)
 def test_diff_first_seen_idempotent(self):
  self.injury('Out','2026-10-21T17:00:00+00:00');self.assertEqual(transitions(self.c),[])
  self.injury('Available',T);self.injury('Available','2026-10-21T18:01:00+00:00')
  es=transitions(self.c);self.assertEqual(len(es),1);self.assertEqual(es[0]['first_seen_at'],T)
  capture(self.c,T);capture(self.c,T)
  self.assertEqual(self.c.execute('select count(*) from news_event').fetchone()[0],1)
 def test_sources_do_not_flip(self):
  self.injury('Out',T)
  insert(self.c,'injury_snapshot',source='other',league='nba',team='A',player='P',status='Available',fetched_at=T,slot=T)
  self.assertEqual(transitions(self.c),[])
 def test_questionable_to_out_escalation(self):
  self.injury('Questionable','2026-10-21T17:00:00+00:00');self.injury('Out',T)
  es=transitions(self.c);self.assertEqual(len(es),1);self.assertEqual((es[0]['old_status'],es[0]['new_status'],es[0]['first_seen_at']),('questionable','out',T))
  self.injury('Questionable','2026-10-21T18:05:00+00:00')
  self.assertEqual(len(transitions(self.c)),1)
 def measurement(self,book='Bovada',move=False):
  pre=dict(book=book,player='P',market='player_points',selection='over',line=20.5,price=-110,nv=.5,fetched_at='2026-10-21T17:59:00+00:00')
  post=dict(pre,fetched_at='2026-10-21T18:01:00+00:00',line=21.0 if move else 20.5)
  return measurements(dict(first_seen_at=T,player='P'),[pre,post],'2026-10-21T18:02:00+00:00')[0]
 def test_lag(self):
  self.assertEqual(self.measurement(move=True)['seconds'],60)
  self.assertIsNone(self.measurement()['seconds'])
 def test_trigger(self):
  event=dict(first_seen_at=T);now='2026-10-21T18:02:00+00:00';start='2026-10-21T19:00:00+00:00'
  target=self.measurement();ref=self.measurement('Pinnacle',True)
  self.assertIsNotNone(trigger(event,target,[ref],now,start,1))
  self.assertIsNone(trigger(event,target,[self.measurement('Pinnacle')],now,start,1))
  self.assertIsNone(trigger(event,self.measurement(move=True),[ref],now,start,1))
  self.assertIsNone(trigger(event,target,[ref],start,start,1))
  self.assertIsNone(trigger(event,target,[ref],now,start,0))
 def test_window(self):
  self.assertTrue(in_window('2026-10-21T19:00:00+00:00',T))
  self.assertFalse(in_window('2026-10-21T20:00:00+00:00',T))
  self.assertFalse(in_window(T,T))
 def test_forbidden_network(self):
  opener=Mock();client=Client(opener=opener)
  for host in ('api.the-odds-api.com','sportsbook-nash.draftkings.com'):
   with self.assertRaises(ValueError):client._open('https://'+host+'/v1')
  opener.assert_not_called()
 def test_robots_fail_closed(self):
  from recorder.news_polling import permitted
  self.assertFalse(permitted('https://api.underdogfantasy.com/v1/over_under_lines'))
  self.assertFalse(permitted('https://api.dabble.com/competitions/active'))
 def test_lineup_and_goalie(self):
  for s,t in [('projected','17:00'),('confirmed','18:00')]:
   insert(self.c,'lineup_snapshot',source='rw',league='nba',event_id='1',team='A',player='P',starter=1,status=s,fetched_at='2026-10-21T'+t+':00+00:00',slot=t)
  self.assertEqual(transitions(self.c)[0]['kind'],'lineup_confirmed')
  for p,s,t in [('G','probable','17:00'),('G','confirmed','18:00'),('H','confirmed','18:05')]:
   insert(self.c,'goalie_snapshot',source='dfo',league='nhl',event_id='2',team='B',goalie=p,status=s,backup=0,fetched_at='2026-10-21T'+t+':00+00:00',slot=t)
  self.assertEqual({e['kind'] for e in transitions(self.c)},{'lineup_confirmed','goalie_confirmed','goalie_changed'})
 def test_complete_confirmed_replacement(self):
  for at,names in [('17:00',['A','B','C','D','E']),('18:00',['A','B','C','D','F'])]:
   for name in names:
    insert(self.c,'lineup_snapshot',source='rw',league='nba',event_id='1',team='T',player=name,starter=1,status='confirmed',fetched_at='2026-10-21T'+at+':00+00:00',slot=at)
  es=transitions(self.c)
  self.assertEqual(len(es),1);self.assertEqual(es[0]['player'],'E');self.assertEqual(es[0]['kind'],'starter_scratched')
 def test_reference_reversion_and_stale_target(self):
  target=self.measurement();ref=self.measurement('Pinnacle',True)
  ref['latest']=dict(ref['pre'],fetched_at='2026-10-21T18:02:00+00:00')
  self.assertIsNone(trigger(dict(first_seen_at=T),target,[ref],'2026-10-21T18:02:00+00:00','2026-10-21T19:00:00+00:00',1))
  self.assertIsNone(trigger(dict(first_seen_at=T),target,[self.measurement('Pinnacle',True)],'2026-10-21T18:10:00+00:00','2026-10-21T19:00:00+00:00',1))
 def test_rotowire_baseline_parser(self):
  from recorder.sources import Sources
  body='<main data-gamedate="2026-10-21"><div class="lineup is-nba"><div class="lineup__time">7:00 PM ET</div><div class="lineup__abbr">ATL</div><div class="lineup__abbr">ORL</div>'
  for side in ('visit','home'):
   body+='<ul class="lineup__list is-'+side+'"><li class="lineup__status is-expected">Expected</li>'
   body+=''.join('<li><a title="'+side+str(i)+'" href="/basketball/player/'+str(i)+'">name</a></li>' for i in range(5))+'</ul>'
  client=Mock();client.get.return_value=body.encode();client.fetched_at={}
  event=dict(event_id='1',away_abbr='ATL',home_abbr='ORL',away='Atlanta Hawks',home='Orlando Magic',start_utc='2026-10-21T23:00:00+00:00')
  n=Sources(self.c,client,datetime(2026,10,21,18,tzinfo=timezone.utc),'test').nba_lineups([event])
  self.assertEqual(n,10)


class NewsSpacingTransactionTest(__import__('unittest').TestCase):
    def test_spacing_inside_open_transaction(self):
        import sqlite3
        from unittest.mock import Mock
        from recorder.http import Client
        c=sqlite3.connect(':memory:')
        c.execute('CREATE TABLE news_host_request(origin TEXT PRIMARY KEY, requested_at REAL)')
        c.execute('CREATE TABLE http_backoff(origin TEXT PRIMARY KEY, blocked_until REAL)')
        c.execute('CREATE TABLE t(x)');c.execute('INSERT INTO t VALUES(1)')
        self.assertTrue(c.in_transaction)
        resp=Mock();resp.read.return_value=b'{}';resp.__enter__=lambda s:s;resp.__exit__=lambda *a:False;resp.headers={}
        cl=Client(opener=Mock(return_value=resp),sleep=lambda s:None,backoff=c);cl.news_spacing=True
        try:cl._open('https://example.com/x')
        except Exception as ex:self.assertNotIn('transaction',str(ex))
        self.assertEqual(c.execute('SELECT count(*) FROM news_host_request').fetchone()[0],1)


class ReportMembershipTest(__import__('unittest').TestCase):
    def test_newly_listed_and_cleared(self):
        import sqlite3
        from recorder.news import report_membership
        c=sqlite3.connect(':memory:');c.row_factory=sqlite3.Row
        c.execute('CREATE TABLE injury_snapshot(id INTEGER PRIMARY KEY, source, league, team, player, status, fetched_at)')
        rows=[('PDF','nba','Raptors','A','Out','2026-10-21T15:00:00+00:00'),('PDF','nba','Raptors','B','Questionable','2026-10-21T15:00:00+00:00'),
              ('PDF','nba','Raptors','A','Out','2026-10-21T17:00:00+00:00'),('PDF','nba','Raptors','C','Out','2026-10-21T17:00:00+00:00'),
              ('PDF','nba','Knicks','Z','Out','2026-10-21T17:00:00+00:00')]
        c.executemany('INSERT INTO injury_snapshot(source,league,team,player,status,fetched_at) VALUES(?,?,?,?,?,?)',rows)
        ids={('nba','1'):dict(league='nba',event_id='1',home='Raptors',away='Knicks',home_abbr='TOR',away_abbr='NYK',start_utc='2026-10-21T23:30:00+00:00')}
        ev={(e['player'],e['old_status'],e['new_status']) for e in report_membership(c,ids)}
        self.assertEqual(ev,{('C','active','out'),('B','questionable','active')})


class LagBucketTest(__import__('unittest').TestCase):
    def test_bucket(self):
        from recorder.news import lag_bucket
        self.assertEqual(lag_bucket('2026-10-21T17:44:59+00:00'),'2026-10-21T17:30:00+00:00')
        self.assertEqual(lag_bucket('2026-10-21T17:45:00+00:00'),'2026-10-21T17:45:00+00:00')
