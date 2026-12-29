import datetime as dt
import json
import tempfile
import unittest
from pathlib import Path
from zoneinfo import ZoneInfo
import forward_logger as logger
import features
import fit_betas

UTC=dt.timezone.utc
class ForwardGuards(unittest.TestCase):
    def test_future_schedule_rejected_and_old_game_not_counted(self):
        decision=dt.datetime(2026,12,4,0,tzinfo=UTC)
        e={'start_utc':'2026-12-04T03:00:00+00:00','home_abbr':'A','away_abbr':'B','schedule_complete_since':'2026-11-01'}
        games=[{'start_utc':'2026-12-03T03:00:00+00:00','home_abbr':'B','away_abbr':'A','known_at':'2026-12-03T00:00:00+00:00','completed':True},
               {'start_utc':'2026-12-01T03:00:00+00:00','home_abbr':'A','away_abbr':'B','known_at':'2026-11-30T00:00:00+00:00','completed':True}]
        f=logger.fatigue('A',e,games,decision)
        self.assertEqual((f['b2b'],f['games_last_6_days'],f['road_trip_game']),(1,2,0))
        games[0]['known_at']='2026-12-04T00:00:01+00:00'
        with self.assertRaises(ValueError): logger.fatigue('A',e,games,decision)
    def test_future_feature_results_raise(self):
        d=dt.datetime(2026,12,4,tzinfo=UTC)
        h=[{'published_at':'2026-12-04T00:00:01+00:00','game_end_at':'2026-12-03T00:00:00+00:00','value':1}]
        with self.assertRaises(ValueError):features.player_streak(h,d)
    def test_player_threshold_and_future_forecast(self):
        q={'market':'PROP:player_points','threshold':2}
        p={'forecast_built_at':'2026-12-03T00:00:00+00:00','market_features_asof':'2026-11-30','pmf':[0.1,0.2,0.3,0.4]}
        now=dt.datetime(2026,12,4,tzinfo=UTC)
        base,raw,_=logger.probability(q,p,'yes',.65,now)
        self.assertAlmostEqual(raw,.7);self.assertAlmostEqual(base,.13*.7+.87*.65)
        p['forecast_built_at']='2026-12-05T00:00:00+00:00'
        base,raw,_=logger.probability(q,p,'yes',.65,now)
        self.assertEqual((base,raw),(.65,None))
    def test_first_observation_not_rewritten(self):
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/'x.jsonl';one={'ticker':'x','side':'yes','ask':.7}
            self.assertEqual(logger.append_new(f,[one]),1)
            self.assertEqual(logger.append_new(f,[dict(one,ask=.8)]),0)
            self.assertEqual(json.loads(f.read_text())['ask'],.7)
    def test_fit_rejects_future_or_closed(self):
        r={'factor':'A2','side':'yes','base_p':.7,'feature':1,'y':1,'tip_utc':'2026-11-20T04:00:00+00:00','decision_at':'2026-11-20T03:00:00+00:00', 'feature_at':'2026-11-20T03:01:00+00:00','base_at':'2026-11-20T02:00:00+00:00','quote_at':'2026-11-20T02:00:00+00:00','outcome_available_at':'2026-11-20T07:00:00+00:00','source_eligible':True,'closed_or_embargoed':False}
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'train';p.write_text(json.dumps(r)+'\n')
            with self.assertRaises(ValueError):fit_betas.read_rows(p)
            r['feature_at']='2026-11-20T02:00:00+00:00';r['closed_or_embargoed']=True;p.write_text(json.dumps(r)+'\n')
            with self.assertRaises(ValueError):fit_betas.read_rows(p)
    def test_spread_team_matching_is_unambiguous(self):
        e={'home':'Atlanta Hawks','away':'Los Angeles Lakers','home_abbr':'ATL','away_abbr':'LAL'}
        q={'market':'SPREAD','raw_json':json.dumps({'yes_sub_title':'Atlanta wins by over 9.5 points'})}
        self.assertEqual(logger.team_for_leg(q,e,None),'ATL')
        q['raw_json']=json.dumps({'yes_sub_title':'Los wins by over 9.5 points'})
        e['home']='Los Angeles Clippers'
        self.assertIsNone(logger.team_for_leg(q,e,None))
    def test_ridge_learns_direction_with_base_as_offset(self):
        rows=[]
        for x,y in [(-1,0),(-1,0),(1,1),(1,1)]:
            rows.append({'factor':'A2','side':'yes','feature':x,'y':y,'base_p':.7})
        result=fit_betas.fit(rows)
        self.assertEqual(result['A2_yes']['status'],'FITTED')
        self.assertGreater(result['A2_yes']['beta'],0)
        self.assertEqual(result['A2_no']['status'],'NOT_FITTED')
    def test_unfinished_prior_game_is_not_counted(self):
        e={'start_utc':'2026-12-05T05:00:00+00:00','home_abbr':'A','away_abbr':'B','schedule_complete_since':'2026-11-01'}
        decision=dt.datetime(2026,12,5,1,tzinfo=UTC)
        h=[{'start_utc':'2026-12-05T00:30:00+00:00','home_abbr':'A','away_abbr':'B','known_at':'2026-12-04T20:00:00+00:00','completed':True}]
        self.assertIsNone(logger.fatigue('A',e,h,decision))
    def test_missing_fit_cannot_produce_probability(self):
        f={'value':1.0}
        self.assertIsNone(logger.fitted_probability(.7,f,'yes',{'A2_yes':{'status':'NOT_FITTED'}}))
        b={'A2_yes':{'status':'FITTED','beta':.3,'mean':0.,'population_sd':1.}}
        self.assertGreater(logger.fitted_probability(.7,f,'yes',b),.7)
    def test_future_tip_history_ignored(self):
        e={'start_utc':'2026-12-05T04:00:00+00:00','home_abbr':'A','away_abbr':'B','schedule_complete_since':'2026-11-01'}
        decision=dt.datetime(2026,12,4,23,tzinfo=UTC)
        h=[{'start_utc':'2026-12-05T05:00:00+00:00','home_abbr':'A','away_abbr':'B','known_at':'2026-12-04T20:00:00+00:00','completed':True}]
        self.assertEqual(logger.fatigue('A',e,h,decision)['games_last_6_days'],0)

if __name__=='__main__':unittest.main()
