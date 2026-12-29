"""App daily distributions belong to a game, not just a player and team."""
import copy
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import app_picks


class AppDailyIdentityTests(unittest.TestCase):
    def setUp(self):
        self.event=dict(league='nba',event_id='SYNTHETIC_GAME',home_abbr='H',away_abbr='A',
                        start_utc='2099-01-02T02:00:00+00:00')
        self.payload=dict(league='nba',date='2099-01-01',players={'synthetic player':dict(
            display='Synthetic Player',athlete_id='12345',team='H',event_id='SYNTHETIC_GAME',
            markets={'player_points':dict(mean=2.,pmf=[.1,.1,.2,.3,.3])})})
        self.pred=dict(player='Synthetic Player',market='player_points',prediction_date='2099-01-01',
                       prediction_athlete_id='12345')
        self.reg=SimpleNamespace(RT={},lock_set=lambda *a:[],
            _dates=lambda e:(None,'2099-01-01','2099-01-02'),
            prop_prob=lambda *a: (_ for _ in ()).throw(AssertionError('unguarded registry fallback')))
        self.app=SimpleNamespace(_reg=self.reg)

    def loader(self,league,day):
        return self.payload if (league,day)==('nba','2099-01-01') else None

    def test_current_pmf_and_both_sides_keep_their_values(self):
        with patch.object(app_picks.runtime,'_load',side_effect=self.loader):
            p=app_picks.model_over(self.app,self.event,self.pred,2.5)
            self.assertAlmostEqual(p,.6)
            self.assertAlmostEqual(app_picks.model_side_probability(self.app,self.event,self.pred,2.5,'under',p),.4)
            self.assertAlmostEqual(app_picks.model_side_probability(self.app,self.event,self.pred,2.,'under',p),.2)

    def test_wrong_event_is_blocked_on_explicit_and_fallback_routes(self):
        self.payload['players']['synthetic player']['event_id']='OTHER_GAME'
        with patch.object(app_picks.runtime,'_load',side_effect=self.loader):
            for pred in (self.pred,{k:v for k,v in self.pred.items() if k!='prediction_date'}):
                self.assertIsNone(app_picks.model_over(self.app,self.event,pred,2.5))

    def test_discovery_binds_native_id_and_filters_wrong_game(self):
        with patch.object(app_picks.runtime,'_load',side_effect=self.loader):
            rows=app_picks.predictions(self.app,self.event)
            self.assertEqual(len(rows),1)
            self.assertEqual(rows[0]['prediction_athlete_id'],'12345')
            self.payload['players']['synthetic player']['event_id']='OTHER_GAME'
            self.assertEqual(app_picks.predictions(self.app,self.event),[])

    def test_unbound_v2_alias_cannot_restore_wrong_discovery(self):
        self.reg.lock_set=lambda *a:[dict(model='nba_points_v2',player='Synthetic Player',
                                         market='player_points',mean=100.,line=100.5)]
        self.payload['players']['synthetic player']['event_id']='OTHER_GAME'
        with patch.object(app_picks.runtime,'_load',side_effect=self.loader):
            self.assertEqual(app_picks.predictions(self.app,self.event),[])

    def test_replacement_source_cannot_change_athlete_under_same_name(self):
        with patch.object(app_picks.runtime,'_load',side_effect=self.loader):
            pred=app_picks.predictions(self.app,self.event)[0]
            self.payload['players']['synthetic player']['athlete_id']='99999'
            self.assertIsNone(app_picks.model_over(self.app,self.event,pred,2.5))

    def test_probability_uses_the_single_checked_source_object(self):
        original=copy.deepcopy(self.payload)
        with patch.object(app_picks.runtime,'_load',side_effect=self.loader) as load, \
             patch.object(app_picks.runtime,'p_over',side_effect=AssertionError('second probability source')):
            self.assertAlmostEqual(app_picks.model_over(self.app,self.event,self.pred,2.5),.6)
            load.assert_called_once_with('nba','2099-01-01')
        self.assertEqual(self.payload,original)

    def test_actual_participation_review_still_abstains(self):
        # An unsupported explicit schema must stay rejected, even with valid IDs.
        self.payload['participation_schema']='SYNTHETIC_UNSUPPORTED_SCHEMA'
        with patch.object(app_picks.runtime,'_load',side_effect=self.loader):
            self.assertIsNone(app_picks.model_over(self.app,self.event,self.pred,2.5))


if __name__=='__main__': unittest.main()
