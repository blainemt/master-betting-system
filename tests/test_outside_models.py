import json
from pathlib import Path
import tempfile
import unittest
from datetime import datetime,timezone,timedelta
from unittest.mock import patch
import app
from outside_models import parsers as p,score,collector,espn
from outside_models.backtest import tier

FIX=Path(__file__).parent/'fixtures/outside_models'

def fixture(name):return (FIX/name).read_text()

class ParserTests(unittest.TestCase):
    def test_sam_record(self):
        r=p.sam_record(fixture('sam_nfl_record.html'))[0]
        self.assertEqual((r['away'],r['home'],r['line']),('WAS','SF',-7.5));self.assertEqual(r['publisher_home'],23)
    def test_cfb_record(self):
        r=p.sam_record(fixture('sam_ncaaf_record.html'))[0];self.assertEqual(r['line'],14.75)
    def test_sheet(self):
        r=p.sheet(fixture('sheet.csv'));self.assertEqual(len(r),2);self.assertEqual(r[0]['line'],5.5)
    def test_sam_boards(self):
        for name in ['sam_nfl.html','sam_nba_index.html']:
            r=p.board(fixture(name),'sam')[0];self.assertIsNotNone(r['edge']);self.assertIsNotNone(r['model_line'])
        self.assertEqual(p.board(fixture('sam_nba_index.html'),'sam')[0]['team'],'Atlanta Hawks')
    def test_sasser_boards(self):
        self.assertEqual(p.board(fixture('sas_nfl.html'),'sasser')[0]['event_id'],'401873010')
        self.assertEqual(p.board(fixture('sas_cfb.html'),'sasser')[0]['line'],-10)
    def test_juke_ticket(self):
        r=p.juke(fixture('juke.html'))[0];self.assertEqual(r['picked_label'],'Oct 14');self.assertEqual(r['entry_prob'],.49)
    def test_pending_tracker_capture(self):
        r=p.juke_pending(fixture('juke_pending.html'))[0]
        self.assertEqual(r['opponents'],['New Mexico State','Sam Houston']);self.assertEqual(r['captured_utc'],'2026-10-21T13:40:00+00:00')
        self.assertEqual(tier(dict(r,source='juke'),{'start_utc':'2026-10-22T00:00Z'}, {})[0],'A_third_party')
    def test_no_substring_school_matching(self):
        e={'home':'Michigan State','home_aliases':{'michiganstate'}}
        self.assertFalse(espn.matches('Michigan',e,'home'))

class EvidenceTests(unittest.TestCase):
    def test_previously_captured_only(self):
        e={'start_utc':'2026-10-18T17:00Z','week':6}
        r=dict(third_party=True,picked_label='Oct 14',source='juke')
        self.assertEqual(tier(r,e,{})[0],'A_third_party')
        r['picked_label']='Oct 18';self.assertEqual(tier(r,e,{})[0],'excluded')
        r['picked_label']='Oct 19';self.assertEqual(tier(r,e,{})[0],'excluded')
    def test_week_and_self_post(self):
        e={'start_utc':'2026-10-18T17:00Z','week':6};r=dict(capper='sam',league='nfl')
        a={'sam':{'nfl':[dict(games_from='2026-10-15',games_to='2026-10-20',announced_utc='2026-10-14T12:00Z',tweet_id='t')]}}
        self.assertEqual(tier(r,e,a)[0],'B_week_announced')
        a['sam']['nfl'][0]['excluded']='ambiguous';self.assertEqual(tier(r,e,a)[0],'excluded')
        r['self_post']=dict(posted_utc='2026-10-18T18:00Z',tweet_id='t');self.assertEqual(tier(r,e,a)[0],'excluded')
    def test_regrade(self):
        self.assertEqual(score.grade(-3,3),'push');self.assertEqual(score.grade(-3,3.5),'win');self.assertEqual(score.grade(6,-7),'loss')
    def test_clv_symmetry_and_push(self):
        for lg in score.SD:
            self.assertAlmostEqual(score.clv_prob(3.5,3,lg)+score.clv_prob(-3.5,-3,lg),1)
            self.assertEqual(score.clv_prob(3,3,lg,.51),.51)
            self.assertGreater(score.clv_prob(4,3,lg),.5)
        self.assertGreater(score.clv_prob(3,2.5),.5)
    def test_projection_proof_and_separation(self):
        rows=[dict(event_id=str(i),start_utc=f'2026-10-{i+1:02}T12:00Z',model_line=-2,close_line=-3,line=-3,league='nfl',result='win',model_proof_tier='B_week_announced') for i in range(3)]
        self.assertEqual(score.value_add(rows,False)['n'],0)
        v=score.value_add(rows,True)
        self.assertNotIn('recalibrated',v['methods']);self.assertIn('separated',v['fit_status']);self.assertIn('shrink_0.1',v['methods'])
    def test_cluster_bootstrap(self):
        rows=[dict(event_id='a',v=1),dict(event_id='a',v=1),dict(event_id='b',v=0)]
        fn=lambda rs:sum(r['v'] for r in rs)/len(rs)
        self.assertEqual(score.bootstrap(rows,fn),score.bootstrap(rows,fn));self.assertEqual(score.bootstrap(rows,fn),[0,1])

class CollectorTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.old=app.DB;app.DB=self.tmp.name+'/db';app.init();self.now=datetime(2026,10,22,12,tzinfo=timezone.utc)
        with app.db() as c:c.execute("INSERT INTO events(event_id,league,start_utc,home,away,home_abbr,away_abbr) VALUES('401873010','nfl','2026-10-23T00:15Z','Chicago Bears','New England Patriots','CHI','NE')")
        self.picks=p.board(fixture('sas_nfl.html'),'sasser')
    def tearDown(self):app.DB=self.old;self.tmp.cleanup()
    def test_dedupe_version_and_log(self):
        with patch('edge_log.log_legs') as log,patch('app.slog'):
            self.assertEqual(collector.freeze(app,'sasser','nfl','url',self.picks,self.now,'sha'),1)
            leg=log.call_args[0][1][0];self.assertEqual(leg['ranking_source'],'capper:sasser');self.assertIsNone(leg['p_model']);self.assertIsNone(leg['p'])
            self.assertEqual(collector.freeze(app,'sasser','nfl','url',self.picks,self.now,'sha'),0)
            self.picks[0]['line']=3.5
            self.assertEqual(collector.freeze(app,'sasser','nfl','url',self.picks,self.now,'sha2'),1)
        with app.db() as c:
            rs=c.execute('SELECT line,posted_at,price FROM capper_picks ORDER BY id').fetchall();self.assertEqual([r[0] for r in rs],[3,3.5]);self.assertEqual(rs[0][1],self.now.isoformat());self.assertIsNone(rs[0][2])
    def test_sam_date_and_quote_pair(self):
        picks=p.board(fixture('sam_nfl.html'),'sam')
        with app.db() as c:
            for side,line in [('away',3),('home',-3)]:c.execute("INSERT INTO quotes(event_id,league,book,market,selection,line,price,fetched_at,pregame) VALUES('401873010','nfl','B','SPREAD',?,?,-110,'2026-10-22T11:59:00+00:00',1)",(side,line))
        with patch('edge_log.log_legs') as log,patch('app.slog'):
            self.assertEqual(collector.freeze(app,'sam','nfl','url',picks,self.now,'sha'),1)
            leg=log.call_args[0][1][0];self.assertEqual(leg['p_market'],.5);self.assertEqual(len(leg['book_prices']),2)
            self.assertEqual(leg['ranking_source'],'capper:sam')
    def test_real_ledger_integration(self):
        with app.db() as c:c.execute("UPDATE events SET start_utc='2099-10-23T00:15Z'")
        with patch('app.slog'):
            self.assertEqual(collector.freeze(app,'sasser','nfl','url',self.picks,self.now,'sha'),1)
        with app.db() as c:
            self.assertEqual(c.execute('SELECT count(*) FROM capper_picks').fetchone()[0],1)
            r=c.execute('SELECT ranking_source,model_prob,flags FROM pick_log').fetchone()
            self.assertEqual(r[0],'capper:sasser');self.assertIsNone(r[1]);self.assertIn('outside_model',json.loads(r[2]))
    def test_refuse_started(self):
        with patch('edge_log.log_legs'),patch('app.slog'):
            self.assertEqual(collector.freeze(app,'sasser','nfl','url',self.picks,self.now+timedelta(days=1),'sha'),0)
    def test_run_throttle_and_failures(self):
        with patch.dict(collector.SOURCES,{'sasser_nfl':collector.SOURCES['sasser_nfl']},clear=True),patch.object(collector,'RAW',Path(self.tmp.name)/'raw'),patch.object(collector,'fetch',return_value=fixture('sas_nfl.html').encode()) as fetch,patch('edge_log.log_legs'),patch('app.slog'):
            collector.run(app,self.now);collector.run(app,self.now);self.assertEqual(fetch.call_count,1)
            with app.db() as c:state=json.loads(c.execute("SELECT v FROM meta WHERE k='outside_models:sasser_nfl'").fetchone()[0]);self.assertEqual(state['frozen_total'],1)
        with patch.dict(collector.SOURCES,{'sasser_nfl':collector.SOURCES['sasser_nfl']},clear=True),patch.object(collector,'fetch',side_effect=OSError('offline')) as fetch,patch('app.slog'):
            for i in (6,12,18,19):collector.run(app,self.now+timedelta(hours=i))
            self.assertEqual(fetch.call_count,3)
    def test_claim_before_fetch_and_raw_first_seen(self):
        rawdir=Path(self.tmp.name)/'raw'
        def fetch(url):
            collector.run(app,self.now)  # A second worker sees the committed claim.
            return fixture('sas_nfl.html').encode()
        with patch.dict(collector.SOURCES,{'sasser_nfl':collector.SOURCES['sasser_nfl']},clear=True),patch.object(collector,'RAW',rawdir),patch.object(collector,'fetch',side_effect=fetch) as upstream,patch('edge_log.log_legs'),patch('app.slog'):
            collector.run(app,self.now)
            collector.run(app,self.now+timedelta(hours=6))
            self.assertEqual(upstream.call_count,2)
        metas=[json.loads(p.read_text()) for p in rawdir.glob('*.json')]
        self.assertEqual(len(metas),2)
        self.assertTrue(all((rawdir/(p.stem+'.html')).exists() for p in rawdir.glob('*.json')))
        self.assertEqual(metas[0]['timestamp_basis'],'collector observation; source publication time unverified')
        with app.db() as c:
            rows=c.execute('SELECT created_at,posted_at FROM capper_picks').fetchall()
            self.assertEqual(len(rows),1)
            self.assertEqual(tuple(rows[0]),(self.now.isoformat(),self.now.isoformat()))

    def test_redirect_refuses_private_board(self):
        with self.assertRaises(ValueError):
            collector.PublicRedirect().redirect_request(None,None,302,'',{},'https://samthemodelman.smmodel.workers.dev/props/')

    def test_fetch_polite_throttle(self):
        from unittest.mock import MagicMock
        response=MagicMock()
        response.__enter__.return_value.read.return_value=b'fixture'
        opener=MagicMock()
        opener.open.return_value=response
        with patch.object(collector,'_LAST_FETCH',10),patch.object(collector.time,'monotonic',return_value=11),patch.object(collector.time,'sleep') as sleep,patch.object(collector.urllib.request,'build_opener',return_value=opener):
            self.assertEqual(collector.fetch(collector.SOURCES['sasser_nfl'][2]),b'fixture')
            sleep.assert_called_once_with(1.0)

    def test_allowlist(self):
        with self.assertRaises(ValueError):collector.fetch('https://samthemodelman.smmodel.workers.dev/props/private')

if __name__=='__main__':unittest.main()
