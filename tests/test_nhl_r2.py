import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, Mock
import numpy as np
import pandas as pd
from models.nhl_r2 import pbp, features, capture, run
from models.projection_v4.metrics import probability

FIXTURES=Path(__file__).parent/'fixtures/nhl_r2'


def synthetic():
    game={'id':1,'homeTeam':{'id':1,'abbrev':'H'},'awayTeam':{'id':2,'abbrev':'A'},'rosterSpots':[{'playerId':p,'teamId':t,'positionCode':pos} for p,t,pos in [(11,1,'C'),(12,1,'D'),(21,2,'C')]],'plays':[]}
    for at,code,typ,detail in [('00:00','1551','faceoff',{}),('01:00','1451','faceoff',{}),('01:10','1451','blocked-shot',{'shootingPlayerId':11,'eventOwnerTeamId':2}),('01:20','1451','missed-shot',{'shootingPlayerId':11,'eventOwnerTeamId':1}),('01:30','1451','shot-on-goal',{'shootingPlayerId':11,'eventOwnerTeamId':1}),('01:40','1451','goal',{'scoringPlayerId':11,'assist1PlayerId':12,'eventOwnerTeamId':1}),('02:00','1551','faceoff',{}),('02:10','1551','shot-on-goal',{'shootingPlayerId':11,'eventOwnerTeamId':1}),('20:00','1551','period-end',{})]:
        game['plays'].append(dict(timeInPeriod=at,situationCode=code,typeDescKey=typ,details=detail,periodDescriptor={'number':1,'periodType':'REG'}))
    shifts=[dict(playerId=p,teamId=t,period=1,startTime='00:00',endTime='20:00',typeCode=517) for p,t in [(11,1),(12,1),(21,2)]]
    shifts.append(dict(playerId=11,teamId=1,period=1,startTime='00:00',endTime='20:00',typeCode=505))
    return game,shifts


class PbpTests(unittest.TestCase):
    def test_strength_counts_and_units(self):
        g,s=synthetic();out=pbp.parse_game(g,s);p=out['players'].set_index('pid');t=out['teams'].set_index('team')
        self.assertEqual(p.loc['11','pp_seconds'],60)
        self.assertEqual(p.loc['21','sh_seconds'],60)
        self.assertEqual(p.loc['11','ev_seconds'],1140)
        self.assertEqual(p.loc['11','icf'],5)
        self.assertEqual(p.loc['11','iff'],4)
        self.assertEqual(p.loc['11','sog'],3)
        self.assertEqual(p.loc['11','goals'],1)
        self.assertEqual(p.loc['12','primary_assists'],1)
        self.assertEqual(p.loc['11','pp_share'],1)
        self.assertEqual(t.loc['A','pk_ca_F'],4)
        self.assertEqual(t.loc['A','pk_soga_F'],2)
        self.assertEqual(p.loc['11','on_cf'],1)
        self.assertEqual(p.loc['21','on_ca'],1)
        self.assertEqual(out['partners'].iloc[0]['seconds'],1140)

    def test_unknown_and_empty_not_ev(self):
        self.assertEqual(pbp.strength('1551',True),'ev')
        self.assertEqual(pbp.strength('1351',True),'pp')
        self.assertEqual(pbp.strength('1351',False),'sh')
        self.assertEqual(pbp.strength('0651',True),'empty')
        self.assertEqual(pbp.strength(None,True),'unknown')
        g,s=synthetic();o=pbp.parse_game(g,[])
        self.assertFalse(o['has_shifts']);self.assertEqual(o['players'].set_index('pid').loc['11','icf'],5)

    def test_partial_pp_share(self):
        g,s=synthetic();s[0]['endTime']='01:30';p=pbp.parse_game(g,s)['players'].set_index('pid')
        self.assertEqual(p.loc['11','pp_share'],.5)


class FeaturesTests(unittest.TestCase):
    def inputs(self):
        panel=[];games={};parsed={}
        for i,stamp in enumerate(['2024-10-01T23:00Z','2024-10-02T23:00Z','2024-10-03T23:00Z','2024-10-03T23:00Z','2024-10-05T23:00Z'],1):
            gid=str(i);g,s=synthetic();g['id']=gid;parsed[gid]=pbp.parse_game(g,s)
            games[gid]=dict(gid=gid,date=stamp[:10],start=pd.Timestamp(stamp),homeTeam='H',awayTeam='A',goalies={'H':'31','A':'32'},goalie_stats={'31':(27,30,'H'),'32':(25,30,'A')})
            for pid,t,h,de in [('11','H',1,0),('12','H',1,1),('21','A',0,0)]:panel.append(dict(gid=gid,pid=pid,date=stamp[:10],team=t,home=h,defense=de,opportunity=20.,points=1.,sog=3.))
        return pd.DataFrame(panel),games,parsed

    def test_every_feature_invariant_to_target_and_future_performance(self):
        panel,games,parsed=self.inputs();odds={gid:(.55,6.) for gid in games}
        before,cols=features.build(panel,games,parsed,odds)
        for gid in games:
            cutoff=games[gid]['start'];pa=panel.copy();ga=copy.deepcopy(games);pp=copy.deepcopy(parsed)
            future=[k for k,v in games.items() if v['start']>=cutoff]
            pa.loc[pa.gid.isin(future),['points','sog','opportunity']]=999.
            for k in future:
                ga[k]['goalie_stats']={'31':(0,999,'H'),'32':(0,999,'A')}
                for table in ('players','teams','partners'):
                    for c in pp[k][table].select_dtypes(include='number'):pp[k][table][c]=999.
            after,other=features.build(pa,ga,pp,odds)
            pd.testing.assert_frame_equal(before.loc[before.gid.eq(gid),cols],after.loc[after.gid.eq(gid),cols])
        self.assertTrue((before["asof"].isna() | (before["asof"]<before.start)).all())
        self.assertEqual(before.loc[before.gid.eq('2'),'b2b'].iloc[0],1)
        self.assertEqual(before.loc[before.gid.eq('3'),'pp_share5'].iloc[0],1)

    def test_dev_blocks(self):
        self.assertTrue(features.allowed('2024-10-01',True));self.assertFalse(features.allowed('2025-10-01',True));self.assertFalse(features.allowed('2026-10-01',True))
        self.assertTrue(features.allowed('2026-10-21',False));self.assertFalse(features.allowed('2026-11-01',False))
        with self.assertRaises(ValueError):run.predict(pd.DataFrame({'block':['confirmatory']}),[],'sog',True)
        with self.assertRaises(ValueError):run.calibrate(pd.DataFrame({'block':['holdout']}),True)


class DistributionTests(unittest.TestCase):
    def test_nb_probability(self):
        p=probability([1,2,4],[2.5]*3,.2)
        self.assertTrue(np.all(np.diff(p)>0));self.assertTrue(np.all((p>0)&(p<1)))
        self.assertTrue(np.isfinite(probability([0,100],[0,10],.1)).all())
        from scipy.stats import nbinom
        dist=nbinom(5,1/(1+.2*2));expected=dist.sf(2)/(dist.sf(2)+dist.cdf(1))
        self.assertAlmostEqual(probability([2],[2],.2)[0],expected)


class CaptureTests(unittest.TestCase):
    def test_dfo_fixture(self):
        rows=capture.parse_dfo((FIXTURES/'dfo_bos.html').read_text(),'now')
        self.assertGreater(len(rows),20);self.assertEqual(rows[0]['teamAbbreviation'],'BOS');self.assertEqual(rows[0]['captured_at'],'now')
        self.assertTrue(any(r['categoryIdentifier']=='pp' for r in rows));self.assertIn('source',rows[0])

    def test_rw_public_and_paywall(self):
        html=(FIXTURES/'rw_pm.html').read_text();rows=capture.parse_rw(html,'now')
        walls=[r for r in rows if r['paywalled']];public=[r for r in rows if not r['paywalled']]
        self.assertGreater(len(walls),0);self.assertGreater(len(public),20)
        self.assertTrue(all(r['minutes'] is None and r['name'] is None for r in walls))
        self.assertEqual(public[0]['name'],'Tyler Herro');self.assertEqual(public[0]['minutes'],33.)
        # Even rendered decoy player rows inside a wall are never extracted.
        html='<div class="lineup proj-min"><div class="lineup__abbr">H</div><h2>Subscriber Exclusive</h2><li class="lineups-viz__player"><div class="lineups-viz__player-name">Private</div><div class="minutes-meter__proj">40</div></li></div>'
        r=capture.parse_rw(html,'now');self.assertEqual(len(r),1);self.assertTrue(r[0]['paywalled']);self.assertIsNone(r[0]['name'])

    def test_daily_skip_and_disallowed_paths(self):
        from datetime import datetime
        from zoneinfo import ZoneInfo
        with tempfile.TemporaryDirectory() as tmp,patch.object(capture,'ROOT',Path(tmp)),patch.object(capture,'PublicClient') as client:
            day=datetime.now(ZoneInfo('America/Los_Angeles')).date().isoformat();p=Path(tmp)/f'data/raw/lineups/runs/{day}.json';p.parent.mkdir(parents=True);p.write_text('{}')
            self.assertTrue(capture.run()['skipped']);client.assert_not_called()
        with self.assertRaises(ValueError):capture.PublicClient().get('https://www.dailyfaceoff.com/api/private')
        with self.assertRaises(ValueError):capture.PublicClient().get('https://www.dailyfaceoff.com/cms/private')

    def test_zero_row_failure_retry_rules(self):
        from datetime import datetime, timezone, timedelta
        with tempfile.TemporaryDirectory() as tmp:
            m=Path(tmp)/'m.json';old=(datetime.now(timezone.utc)-timedelta(hours=2)).isoformat();new=datetime.now(timezone.utc).isoformat()
            m.write_text(json.dumps({'rows':0,'finished_at':old}));self.assertTrue(capture.retry_allowed(m))
            m.write_text(json.dumps({'rows':0,'finished_at':new}));self.assertFalse(capture.retry_allowed(m))
            m.write_text(json.dumps({'rows':5,'finished_at':old}));self.assertFalse(capture.retry_allowed(m))
            m.write_text(json.dumps({'rows':0}));self.assertFalse(capture.retry_allowed(m))
            m.write_text(json.dumps({'rows':0,'finished_at':old,'attempts':3}));self.assertFalse(capture.retry_allowed(m))

    def test_sqlite_preserves_capture(self):
        import sqlite3
        rows=capture.parse_dfo((FIXTURES/'dfo_bos.html').read_text(),'now')
        with sqlite3.connect(':memory:') as db:
            capture.persist(db,'dfo_lines',[dict(rows[0],snapshot_day='2026-10-21')])
            self.assertEqual(db.execute('SELECT captured_at FROM dfo_lines').fetchone()[0],'now')


class DevGuardTests(unittest.TestCase):
    def test_cli_does_not_write_confirmatory_outputs(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(run,'CACHE',Path(tmp)),patch.object(run,'evaluate',return_value=({},{})) as evaluate,patch('builtins.print'):
            run.main(['--dev']);evaluate.assert_called_once_with(True)
            self.assertTrue(json.loads((Path(tmp)/'dev_results.json').read_text())['dev'])

    def test_contract_query_bounded_before_join(self):
        with patch.object(run.sqlite3,'connect') as conn,patch.object(run,'contracts',return_value=([],[],{})) as c:
            run.joined(True)
            self.assertEqual(c.call_args.kwargs['end'],'2025-06-30')

if __name__=='__main__':unittest.main()


class EspnLeakTests(unittest.TestCase):
    def test_live_odds_providers_excluded(self):
        import gzip
        ev={'events':[{'date':'2025-11-11T00:00Z','teams':{'home':{'name':'Home Club'},'away':{'name':'Away Club'}},'odds':[
            {'provider':{'id':'1','name':'ESPN BET'},'homeTeamOdds':{'close':{'moneyLine':{'american':'-150'}}},'awayTeamOdds':{'close':{'moneyLine':{'american':'+130'}}}},
            {'provider':{'id':'2','name':'ESPN Bet - Live Odds'},'homeTeamOdds':{'current':{'moneyLine':{'american':'+2000'}}},'awayTeamOdds':{'current':{'moneyLine':{'american':'-5000'}}}}]}]}
        with tempfile.TemporaryDirectory() as tmp:
            d=Path(tmp)/'data/raw/nhl_espn';d.mkdir(parents=True)
            with gzip.open(d/'20251110.json.gz','wt') as f:json.dump(ev,f)
            with patch.object(features,'ROOT',Path(tmp)):
                out=features.espn_odds({'g':{'homeTeam_name':'Home Club','awayTeam_name':'Away Club','start':pd.Timestamp('2025-11-11T00:00Z')}})
        self.assertGreater(out['g'][0],.5)


class GranularTests(unittest.TestCase):
    def _frames(self,bump=0.):
        from models.nhl_r2 import granular
        rows=[];G=[]
        teams=[('BOS','TOR'),('TOR','MTL'),('BOS','MTL'),('MTL','BOS')]
        for i,(h,a) in enumerate(teams):
            gid=f'g{i}';start=pd.Timestamp('2025-10-01T23:00Z')+pd.Timedelta(days=2*i)
            for t in (h,a):
                for j,dfl in enumerate((0,0,1)):
                    pid=f'{t}{j}';rows.append(dict(gid=gid,pid=pid,team=t,start=start,date=str(start.date()),home=int(t==h),defense=dfl,win_prob=.55,toi=17.))
                    extra=bump if i==3 else 0.
                    G.append(dict(gid=gid,pid=pid,shift_seconds=1000+extra,lead_seconds=300+extra,trail_seconds=300,tied_seconds=400,fo_starts=6,oz_starts=2+extra,dz_starts=2,icf_lead=1+extra,icf_trail=2,icf_tied=1,has_shifts=True))
        return pd.DataFrame(rows),pd.DataFrame(G)
    def fake_load(self,gid):
        players=pd.DataFrame([dict(pid=f'{t}{j}',five_seconds=800.,on_ca=10.,pp_share=.5 if j==0 else 0.) for t in ('BOS','TOR','MTL') for j in range(3)])
        return {'players':players,'has_shifts':True}
    def test_prior_features_ignore_target_game(self):
        from models.nhl_r2 import granular
        with patch('models.nhl_r2.pbp.load_game',side_effect=self.fake_load):
            d,G=self._frames(0.);a=granular.prior_features(d,G)
            d2,G2=self._frames(500.);b=granular.prior_features(d2,G2)
        last=a.gid.eq('g3')
        for c in granular.R2B_COLS:
            pd.testing.assert_series_equal(a.loc[last,c].reset_index(drop=True),b.loc[b.gid.eq('g3'),c].reset_index(drop=True),check_names=False)
        self.assertTrue(np.isfinite(a.loc[a.gid.eq('g2'),'travel_km']).all())
