import json
import sqlite3
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch
from recorder.storage import SCHEMAS, connect, insert
from recorder.schedule import due_slots, morning_slot, utc
from recorder.http import Client
from recorder.run import isolated
from recorder.sources import Sources
from models.lab.snapshots import build,candidates,MIN_N
NOW=datetime(2026,10,21,18,tzinfo=timezone.utc)
class StorageTests(unittest.TestCase):
    def setUp(self):self.c=connect(':memory:')
    def tearDown(self):self.c.close()
    def test_all_append_only(self):
        for table in SCHEMAS:
            self.c.execute(f'INSERT INTO {table}(payload_hash) VALUES(?)',(table,))
            for action in (f'UPDATE {table} SET payload_hash="new"',f'DELETE FROM {table}'):
                with self.assertRaises(sqlite3.IntegrityError):self.c.execute(action)
    def test_idempotence_and_changes(self):
        r=dict(source='fixture',league='nba',event_id='1',market='TOTAL',player='',selection='over',line=220.5,price=-110,slot='T-2h',fetched_at=NOW.isoformat())
        self.assertEqual(insert(self.c,'line_snapshot',**r),1)
        r['fetched_at']=(NOW+timedelta(minutes=1)).isoformat()
        self.assertEqual(insert(self.c,'line_snapshot',**r),0)
        r['price']=-115;self.assertEqual(insert(self.c,'line_snapshot',**r),1)
        r['slot']='T-15m';self.assertEqual(insert(self.c,'line_snapshot',**r),1)
    def test_status_changes_new_rows(self):
        r=dict(source='fixture',league='nba',team='Lakers',player='P',status='Questionable',slot='T-2h',fetched_at=NOW.isoformat())
        insert(self.c,'injury_snapshot',**r);r['status']='Out';insert(self.c,'injury_snapshot',**r)
        self.assertEqual(self.c.execute('select count(*) from injury_snapshot').fetchone()[0],2)
    def test_source_isolation(self):
        isolated(self.c,'broken','nba','1','T-2h',lambda:1/0,NOW)
        isolated(self.c,'working','nba','1','T-2h',lambda:insert(self.c,'line_snapshot',source='fixture',slot='T-2h'),NOW)
        self.assertEqual([r[0] for r in self.c.execute('select status from snapshot_run order by id')],['error','ok'])
        self.assertEqual(self.c.execute('select count(*) from line_snapshot').fetchone()[0],1)
class ScheduleTests(unittest.TestCase):
    def test_missed_and_start_boundary(self):
        start=NOW+timedelta(minutes=14)
        self.assertEqual(due_slots(start,NOW),['T-6h','T-2h','T-60m','T-15m'])
        self.assertEqual(due_slots(start,NOW,['T-6h','T-2h','T-60m']),['T-15m'])
        self.assertEqual(due_slots(start,start),[])
        self.assertEqual(due_slots(start,start-timedelta(minutes=3))[-1],'T-3m')
    def test_dst_and_midnight(self):
        self.assertEqual(due_slots('2026-11-01T01:30:00-08:00','2026-11-01T01:30:00-07:00'),['T-6h','T-2h','T-60m'])
        self.assertEqual(due_slots('2026-10-22T00:30:00-07:00','2026-10-21T22:30:00-07:00'),['T-6h','T-2h'])
        self.assertEqual(morning_slot('2026-11-01T08:00:00-08:00'),'morning:2026-11-01')
        with self.assertRaises(ValueError):utc('2026-01-01T12:00:00')
class HttpTests(unittest.TestCase):
    def test_paid_odds_never_opened_even_with_key(self):
        with patch.dict('os.environ',{'ODDS_API_KEY':'forbidden'}):
            opened=[]
            def opener(req,timeout):
                opened.append(req.full_url)
                raise AssertionError('network forbidden')
            client=Client(opener=opener)
            for url in ('https://api.the-odds-api.com/v4/sports','https://api.the-odds-api.com/robots.txt'):
                with self.assertRaises(ValueError):client.get(url)
            self.assertEqual(opened,[])
        import recorder.sources as sources
        import inspect
        self.assertNotIn('refresh_oddsapi',inspect.getsource(sources))
        self.assertNotIn('ODDS_API_KEY',inspect.getsource(sources))
    def test_robots_spacing_budget_and_cache(self):
        import io
        opened=[];clock=[0.];waits=[]
        def sleep(n):waits.append(n);clock[0]+=n
        def opener(req,timeout):
            opened.append(req.full_url)
            return io.BytesIO(b'User-agent: *\nDisallow: /private\n' if req.full_url.endswith('/robots.txt') else b'{}')
        client=Client(limit=3,opener=opener,sleep=sleep,clock=lambda:clock[0])
        self.assertEqual(client.json('https://example.test/a'),{})
        client.get('https://example.test/a')
        with self.assertRaises(RuntimeError):client.get('https://example.test/private')
        client.get('https://example.test/b')
        with self.assertRaises(RuntimeError):client.get('https://example.test/c')
        self.assertEqual(len(opened),3);self.assertEqual(waits,[2.,2.])
class FixtureTests(unittest.TestCase):
    def test_scoreboard_and_injuries(self):
        fixture={'events':[{'id':'1','date':(NOW+timedelta(hours=2)).isoformat(),'competitions':[{'competitors':[{'homeAway':'home','team':{'displayName':'Home','abbreviation':'H'}},{'homeAway':'away','team':{'displayName':'Away','abbreviation':'A'}}],'odds':[{'overUnder':220.5,'spread':4.5,'homeTeamOdds':{'favorite':True},'awayTeamOdds':{'favorite':False}}]}]}]}
        class Fake:
            def get(self,url):return json.dumps({'injuries':[{'displayName':'Home','injuries':[{'athlete':{'displayName':'Player'},'status':'Out'}]}]} if url.endswith('/injuries') else fixture).encode()
        c=connect(':memory:');s=Sources(c,Fake(),NOW,'T-2h');games=s.scoreboard('nba',NOW.date());s.injuries('nba')
        self.assertEqual(games[0]['event_id'],'1');self.assertEqual(c.execute('select count(*) from line_snapshot').fetchone()[0],4)
        self.assertEqual(c.execute('select status from injury_snapshot').fetchone()[0],'Out');c.close()
class ClueTests(unittest.TestCase):
    def test_clue_n_gating_and_pregame_cutoff(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'snap.db';c=connect(p)
            r=dict(league='nba',event_id='1',player='P',market='player_points',start_utc=(NOW+timedelta(hours=2)).isoformat())
            for stamp,line in ((NOW,2.5),(NOW+timedelta(hours=1),4.5),(NOW+timedelta(hours=3),99)):
                insert(c,'line_snapshot',source='fixture',league='nba',event_id='1',player='P',market='PROP:player_points',selection='over',line=line,slot=stamp.isoformat(),fetched_at=stamp.isoformat())
            c.commit()
            self.assertEqual(build(c,'line movement',r),[2.,2.])
            cs=candidates(p,[r]);m=next(x for x in cs if x['clue']=='line movement')
            self.assertEqual(m['status'],'insufficient N: 1/300');self.assertEqual(MIN_N,300)
            self.assertIsNone(build(c,'late injury / vacated usage',r));self.assertIsNone(build(c,'lineup changes',r));c.close()
    def test_vacated_share_status_change(self):
        c=connect(':memory:');start=NOW+timedelta(hours=2)
        r=dict(league='nba',event_id='1',team='Home',player='P',start_utc=start.isoformat(),usage_asof=(NOW-timedelta(days=1)).isoformat(),usage_shares={'Teammate':.3})
        for t,status in ((start-timedelta(hours=8),'Questionable'),(NOW,'Out')):
            insert(c,'injury_snapshot',source='fixture',league='nba',team='Home',player='Teammate',status=status,slot=t.isoformat(),fetched_at=t.isoformat())
        self.assertEqual(build(c,'late injury / vacated usage',r),[.3]);c.close()
if __name__=='__main__':unittest.main()

class MoreFixtureTests(unittest.TestCase):
    def test_official_nfl_static_table(self):
        body=b'<div class="d3-o-section-sub-title"><span>Patriots</span></div><table><thead><th>Practice Status</th><th>Game Status</th></thead><tr><td><a>Test Player</a></td><td>WR</td><td>Knee</td><td>Limited</td><td>Questionable</td></tr></table>'
        class Fake:
            def get(self,url):return body
        c=connect(':memory:');Sources(c,Fake(),NOW,'T-2h').nfl_official()
        row=c.execute('SELECT * FROM injury_snapshot').fetchone()
        self.assertEqual((row['player'],row['team'],row['status']),('Test Player','Patriots','Questionable'));c.close()
    def test_dailyfaceoff_unconfirmed_is_unknown(self):
        data={'props':{'pageProps':{'data':[dict(dateGmt=(NOW+timedelta(hours=2)).isoformat(),homeTeamAbbreviation='H',awayTeamAbbreviation='A',homeGoalieName='Home Goalie',awayGoalieName='Away Goalie',homeNewsStrengthName='Confirmed',awayNewsStrengthName=None)]}}}
        body=('<script id="__NEXT_DATA__" type="application/json">'+json.dumps(data)+'</script>').encode()
        class Fake:
            def get(self,url):return body
        c=connect(':memory:');e=dict(event_id='1',home_abbr='H',away_abbr='A',start_utc=(NOW+timedelta(hours=2)).isoformat())
        Sources(c,Fake(),NOW,'T-2h').dailyfaceoff([e]);rows=c.execute('SELECT status,backup FROM goalie_snapshot ORDER BY id').fetchall()
        self.assertEqual([tuple(x) for x in rows],[('confirmed',None),('unknown',None)]);c.close()
    def test_game_contract_parser(self):
        from recorder.direct_lines import parse_games
        data=[{'type':'GAMEEVENT','id':1,'description':'Away @ Home','startTime':NOW.timestamp()*1000,'displayGroups':[{'markets':[{'description':'Spread','period':{'main':True},'outcomes':[{'type':'H','price':{'handicap':-4.5,'american':'-110'}}]}]}]}]
        self.assertEqual(parse_games('Bovada',data,'nba')[0]['line'],-4.5)
    def test_lock_prevents_external_runner(self):
        import fcntl,os,subprocess
        with tempfile.TemporaryDirectory() as tmp:
            db=str(Path(tmp)/'db')
            with open(db+'.lock','a') as lock:
                fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
                result=subprocess.run(['python3','-m','recorder.run','--once'],env=dict(os.environ,MB_SNAPSHOT_DB=db),capture_output=True,text=True,timeout=10)
            self.assertEqual(result.returncode,0);self.assertIn('already running',result.stderr);self.assertFalse(Path(db).exists())
    def test_n_threshold_deduplicates_outcomes(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'snap.db';c=connect(p);outcomes=[]
            for i in range(300):
                r=dict(league='nba',event_id=str(i),player='P',market='player_points',start_utc=(NOW+timedelta(hours=2)).isoformat())
                outcomes.append(r)
                insert(c,'line_snapshot',source='fixture',league='nba',event_id=str(i),market='SPREAD',line=-7.5,slot='T-2h',fetched_at=NOW.isoformat())
            c.commit();c.close()
            cs=candidates(p,outcomes+outcomes)
            blowout=next(x for x in cs if x['clue']=='blowout via spread')
            self.assertEqual((blowout['n'],blowout['status']),(300,'eligible'))
    def test_enabled_dabble_uses_repo_parser(self):
        import feeds
        fixture=json.loads((Path(__file__).resolve().parents[1]/'research/odds_samples/dabble_nba_joined.json').read_text())
        start=fixture['fixture']['advertisedStart']
        class Fake:
            def get(self,url):
                return json.dumps({'data':[{'id':'nba','code':'NBA'}]} if url.endswith('/active') else fixture).encode()
        c=connect(':memory:');s=Sources(c,Fake(),utc(start)-timedelta(hours=2),'T-2h')
        e=dict(event_id='1',home='Orlando Magic',away='Atlanta Hawks',home_abbr='ORL',away_abbr='ATL',start_utc=utc(start).isoformat())
        with patch.dict('os.environ',{'DIRECT_FEEDS':'api.dabble.com'}):
            self.assertTrue(feeds.allowed('Dabble'));s.direct('Dabble','nba',[e])
        self.assertGreater(c.execute('SELECT count(*) FROM line_snapshot').fetchone()[0],0);c.close()
    def test_eligible_clues_enter_walk_forward_evaluation(self):
        from models.lab.snapshots import evaluate
        samples=[]
        for i in range(400):
            x=float(i%7)
            samples.append(dict(league='nba',event_id=str(i),player='P',market='player_points',start_utc=(NOW+timedelta(days=i//4)).isoformat(),features=[x],mean=10.,line=10.5,actual=10.+x+(i%3-1)*.2))
        candidate=dict(clue='line movement',sport='nba',market='player_points',n=400,minimum_n=300,status='eligible',samples=samples)
        with patch('models.lab.snapshots.candidates',return_value=[candidate]):
            rows,pending=evaluate()
        self.assertEqual(pending,[]);self.assertEqual(len(rows),1)
        self.assertIn('confirmation',rows[0]);self.assertGreater(rows[0]['clusters'],1)
        self.assertGreaterEqual(rows[0]['p_value'],0);self.assertLessEqual(rows[0]['p_value'],1)
    def test_pdf_receipt_survives_missing_extractor(self):
        urls=[]
        class Fake:
            def get(self,url):urls.append(url);return b'%PDF-fixture'
        c=connect(':memory:')
        with patch('recorder.sources.shutil.which',return_value=None):
            with self.assertRaisesRegex(RuntimeError,'pdftotext unavailable'):Sources(c,Fake(),NOW,'T-2h').nba_pdf()
        self.assertTrue(urls[0].endswith('Injury-Report_2026-10-21_02_00PM.pdf'))
        self.assertEqual(c.execute('select count(*) from raw_blob').fetchone()[0],1);c.close()
