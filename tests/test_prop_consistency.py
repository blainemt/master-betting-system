"""Daily PMFs are the probability contract, independent of promotion state."""
import math
import unittest
from unittest.mock import patch
import app
import app_picks
import picks
from models import registry
from models.v2 import runtime


class DailyConsistencyTests(unittest.TestCase):
    def test_every_daily_count_distribution(self):
        for league in ('nba', 'nhl'):
            event=dict(league=league,start_utc='2026-10-22T00:00:00+00:00')
            for player, pl in runtime.players(league,'2026-10-21').items():
                for market, dist in pl['markets'].items():
                    if not dist.get('pmf'): continue
                    pred=dict(player=pl['display'],market=market,prediction_date='2026-10-21')
                    target=dict(event,event_id=pl.get('event_id'),home_abbr=pl['team'],away_abbr='TEST_OPPONENT')
                    previous=1.
                    for line in [-.5]+[i+.5 for i in range(len(dist['pmf'])+1)]:
                        expected=max(0.,min(1.,1-sum(dist['pmf'][:max(0,math.floor(line)+1)])))
                        actual=app_picks.model_over(app,target,pred,line)
                        self.assertAlmostEqual(actual,expected,delta=1e-6)
                        self.assertLessEqual(actual,previous+1e-12)
                        previous=actual
                    with patch.dict(registry.SHIPPED,{league:{}}):
                        self.assertAlmostEqual(registry.prop_prob(target,market,2.5,player),runtime.p_over(league,'2026-10-21',player,market,2.5))

    def test_disagreement_safety_extreme_and_both_sides(self):
        for model in (.001,.999):
            leg=dict(player='Example',market='PROP:player_rebounds',p_model=model,p_market=.52,playable=True,p=.9,event_id='g',id='1')
            p,_=picks.true_prob(leg)
            self.assertLessEqual(abs(p-.52),.1*abs(model-.52)+1e-12)
            self.assertEqual(picks.uncertainty_label(leg),'Low')
            self.assertEqual(app_picks.select_legs([leg],1,False),[])

    def test_zero_and_injured_predictions(self):
        for pred in (dict(mean=0),dict(mean=10,injury_status='Out'),dict(mean=10,injury_status='Doubtful')):
            self.assertTrue(app_picks.degenerate(pred))

    def test_news_exclusion_does_not_require_edge(self):
        import tempfile
        import os
        import edge_log
        with tempfile.TemporaryDirectory() as directory, patch.object(app, 'DB', os.path.join(directory,'injury.db')):
            app.init()
            leg=dict(id='inj',event_id='g',league='nba',player='Unavailable',market='PROP:player_rebounds',selection='under',line=5.5,p_model=.5,p_market=.5,p=.5,playable=True)
            for status in ('Out','Doubtful','injured'):
                result=edge_log.enrich(app,[dict(leg,injury_status=status)])[0]
                self.assertFalse(result['playable'])
                self.assertIn('injury:',result['excluded_reason'])
