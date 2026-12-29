"""Offline failure and construction checks. Never imports execution scripts."""
from copy import deepcopy
from datetime import timedelta
import math
from pathlib import Path
import json
import sys
import tempfile
import unittest
from unittest.mock import patch
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from research.megaparlay.common import stamp, wilson, event_day
from research.megaparlay.build import admissible,evidence_ok,solve,payout_bound,ticket_metrics,document,bind_certificate,SELECTION_POLICY,ELIGIBILITY_POLICY,SLOTS,build
from research.megaparlay.replay import settlement
from research.megaparlay.selected_tail import choose, qualifies

ASOF=stamp('2026-11-05T18:00:00Z')


def leg(i,game=None):
    c=dict(status='passed',sport='nba',market='player_points',model_version='frozen-v1',mode='pregame',side='yes',
        available_after='2026-10-30T10:00:00Z',
        validation=dict(games=1000,wins=980,wilson_lower=wilson(980,1000)[0],start_at='2025-01-01T00:00:00Z',end_at='2025-12-31T23:00:00Z'),
        test=dict(games=1000,wins=980,wilson_lower=wilson(980,1000)[0],start_at='2026-01-01T00:00:00Z',end_at='2026-10-29T23:00:00Z'),
        rule_applies=True,min_line=0,max_line=10,p_min=.90,p_max=.98)
    c.update(evidence_basis='out_of_time_selected_legs',selection_policy=SELECTION_POLICY,
        eligibility_policy=ELIGIBILITY_POLICY,venue='Kalshi',combo_collection='KXMVECROSSCATEGORY-R')
    for window in ('validation','test'):
        c[window].update(trial_unit='unique_physical_game',dates=50,date_cluster_lower=.96)
    return dict(ticker=f'KXTEST-{i}',event=f'E{i}',player=f'Player {i}',team='HOME',leg='5+ points',game=f'G{game if game is not None else i}',
        game_id=f'G{game if game is not None else i}',start_utc='2026-11-06T02:00:00Z',sport='nba',p=.95,price=.90,
        selection='yes',line=4.5,certified=True,certification=c,market='player_points',model_version='frozen-v1',
        captured_at='2026-11-05T17:59:00Z',model_generated='2026-11-05T17:00:00Z',ask_size=10,status='active',
        combo_eligible=True,probability_source='frozen prior-only own model',kind='PROP',
        risk_features=dict(injury_status='active',team_changed=False,newcomer_without_prior=False))


class MegaparlayTest(unittest.TestCase):
    def setUp(self):
        # These synthetic certificates exercise the task-local gate/optimizer.
        # The shared registry has its own mandatory front gate; a rejecting
        # registry would hide every local condition this unit suite measures.
        # test_forward_panel separately verifies the real front gate rejects.
        gate = patch('research.calibration_registry.adapters.review',
                     side_effect=lambda rows, *args: (rows, []))
        gate.start()
        self.addCleanup(gate.stop)

    def test_certificate_gate_and_scope(self):
        r=leg(1);self.assertIsNone(admissible(r,ASOF,'2026-11-05'))
        for field,value,expected in [('certified',False,'no_matching_certificate'),('p',.84,'below_calibrated_probability_floor'),
               ('selection','no','legacy_execution_supports_yes_only'),('price',.96,'no_value_or_no_ask'),
               ('game_id',None,'missing_physical_game_id')]:
            x=deepcopy(r);x[field]=value;self.assertEqual(admissible(x,ASOF,'2026-11-05'),expected)
        r['certification']['model_version']='some-other-model';self.assertEqual(evidence_ok(r,.85,ASOF),'certificate_scope_mismatch')

    def test_registry_ignores_forged_embedded_evidence(self):
        r=leg(1)
        bound=bind_certificate(r,dict(buckets=[]))
        self.assertFalse(bound['certified']);self.assertIsNone(bound['certification'])
        c=dict(r['certification'],id='v1',rule='all');r['certificate_id']='v1'
        self.assertIsNone(admissible(bind_certificate(r,dict(buckets=[c])),ASOF))
        c['rule']='stable_low_rung'
        self.assertEqual(admissible(bind_certificate(r,dict(buckets=[c])),ASOF),'certificate_feature_rule_not_met')

    def test_broad_or_other_selection_evidence_cannot_authorize_edge_subset(self):
        for field,value in [('evidence_basis','broad_synthetic_ladder'),('selection_policy','maximum_probability'),
                            ('venue','Dabble'),('eligibility_policy','unfiltered'),('combo_collection',None)]:
            r=leg(1);r['certification'][field]=value
            self.assertEqual(evidence_ok(r,.85,ASOF),'certificate_selected_policy_scope_missing_or_mismatched')
        r=leg(1);r['model_version']=None;r['certification']['model_version']=None
        self.assertEqual(evidence_ok(r,.85,ASOF),'missing_frozen_model_version')
        r=leg(1);r['certification']['test']['dates']=3
        self.assertEqual(evidence_ok(r,.85,ASOF),'insufficient_selected_date_evidence')
        r=leg(1);r['certification']['test']['date_cluster_lower']=.8
        self.assertEqual(evidence_ok(r,.85,ASOF),'selected_date_cluster_floor_not_met')

    def test_100x_policy_and_no_unearned_honest_chance(self):
        self.assertTrue(all(target>=100 for _,target,_ in SLOTS))
        r=leg(1);m=ticket_metrics([r])
        self.assertIsNone(m['honest_hit_probability'])
        self.assertAlmostEqual(m['selected_leg_hit_probability_independence_scenario'],.98)
        self.assertAlmostEqual(m['model_hit_probability_independence_scenario'],.95)
        r['certification'].pop('selection_policy')
        self.assertIsNone(ticket_metrics([r])['selected_leg_hit_probability_independence_scenario'])

    def test_full_builder_keeps_100x_minimum_and_reports_physical_overlap(self):
        rows=[dict(leg(i),certificate_id='fixture') for i in range(130)]
        certificate=dict(rows[0]['certification'],id='fixture',rule='all')
        writes={}
        with tempfile.TemporaryDirectory() as temp:
            registry=Path(temp)/'registry.json'
            registry.write_text(json.dumps(dict(schema=1,buckets=[certificate])))
            with patch('research.megaparlay.build.write',side_effect=lambda p,v:writes.update({Path(p).name:v})),patch('builtins.print'):
                result=build(rows,Path(temp)/'drafts',ASOF,'2026-11-05',registry_path=registry)
            self.assertEqual(len(result['tickets']),4)
            for t in result['tickets']:
                self.assertEqual(t['status'],'draft')
                self.assertGreaterEqual(t['executable_multiplier_estimate']['70'],100)
                self.assertIsNone(t['honest_hit_probability'])
            self.assertFalse(any('SAFE' in n for n in writes))
            for pair in result['physical_game_overlap']:
                a=writes['chosen_'+pair['first']+'.json']['legs'];b=writes['chosen_'+pair['second']+'.json']['legs']
                self.assertEqual(set(pair['shared_games']),{r['game_id'] for r in a}&{r['game_id'] for r in b})
            self.assertEqual(result['policy']['proposed_stake_dollars'],0)
            with self.assertRaisesRegex(ValueError,'changed floor needs separate evidence'):
                build(rows,Path(temp)/'other',ASOF,floor=.8,registry_path=registry)

    def test_certificate_windows_and_edge_allowance(self):
        r=leg(1);r['certification']['test']['start_at']='2025-12-01T00:00:00Z'
        self.assertEqual(evidence_ok(r,.85,ASOF),'certificate_overlapping_evaluation_windows')
        r=leg(1);r['certification']['test']['end_at']='2026-11-06T00:00:00Z'
        self.assertEqual(evidence_ok(r,.85,ASOF),'certificate_missing_or_future_chronology')
        r=leg(1);r['price']=.94
        self.assertEqual(admissible(r,ASOF),'edge_below_fee_and_uncertainty_margin')
        r=leg(1);r['probability_available_after']='not-a-timestamp'
        self.assertEqual(admissible(r,ASOF),'future_or_invalid_calibration_artifact')

    def test_selected_tail_ranking_cannot_see_outcome(self):
        a=dict(sport='nba',stat='rebounds',side='over',risk='stable',p=.95,mean=7,line=1.5,pid='1',y=0)
        b=dict(a,p=.96,pid='2',y=1)
        self.assertTrue(qualifies(a));self.assertEqual(choose(a,b)['pid'],'2')
        a['y']=1;b['y']=0
        self.assertEqual(choose(a,b)['pid'],'2')
        self.assertFalse(qualifies(dict(a,side='under')))

    def test_wilson_uses_games_and_claimed_probability(self):
        r=leg(1);r['certification']['test'].update(games=100,wins=100,wilson_lower=.99)
        self.assertIsNone(evidence_ok(r,.85,ASOF))
        r['certification']['test'].update(games=10,wins=10,wilson_lower=.99)
        self.assertEqual(evidence_ok(r,.85,ASOF),'insufficient_independent_game_evidence')
        r=leg(1);r['certification']['test'].update(games=1000,wins=900,wilson_lower=.99)
        self.assertEqual(evidence_ok(r,.85,ASOF),'wilson_floor_not_met')

    def test_stale_and_future_state_rejected(self):
        for field,value,why in [('captured_at','2026-11-05T17:00:00Z','stale_or_future_quote'),
              ('captured_at','2026-11-05T18:01:00Z','stale_or_future_quote'),
              ('model_generated','2026-11-05T18:01:00Z','missing_or_future_locked_forecast'),
              ('start_utc','2026-11-05T18:10:00Z','already_started_or_near_start')]:
            r=leg(1);r[field]=value;self.assertEqual(admissible(r,ASOF),why)

    def test_targets_overlap_and_maximum_one_game(self):
        rows=[leg(i) for i in range(100)]+[leg(101+i,i) for i in range(100)]
        a,info=solve(rows,30,50)
        self.assertIsInstance(info,dict);self.assertGreaterEqual(.70/math.prod(r['price'] for r in a),30-1e-6)
        self.assertEqual(len({r['game_id'] for r in a}),len(a))
        previous=[r['ticker'] for r in a];b,_=solve(rows,50,previous=previous)
        overlap=sum(r['ticker'] in previous for r in b)
        self.assertGreaterEqual(overlap,math.ceil(.25*len(a)));self.assertLessEqual(overlap,math.floor(.75*len(a)))
        self.assertLessEqual(len({r['game_id'] for r in a}&{r['game_id'] for r in b}),math.floor(.75*len(a)))
        c,_=solve(rows,100);self.assertGreaterEqual(ticket_metrics(c)['executable_multiplier_estimate']['70'],100-1e-6)

    def test_101_leg_limit_and_no_weak_padding(self):
        rows=[dict(leg(i),price=.96,p=.98) for i in range(150)]
        legs,_=solve(rows,40,max_legs=101);self.assertLessEqual(len(legs),101)
        self.assertIsNone(solve(rows,1000,max_legs=101)[0])
        self.assertIsNone(solve([],30)[0])

    def test_alternate_rungs_do_not_inflate_capacity(self):
        rows=[leg(i,0) for i in range(100)]
        self.assertEqual(payout_bound(rows)['games'],1)
        self.assertAlmostEqual(payout_bound(rows)['posted_upper'],1/.9)
        self.assertIsNone(solve(rows,30)[0])

    def test_retention_direction_and_scalar_grading(self):
        m=ticket_metrics([leg(i) for i in range(40)])
        self.assertLess(m['executable_multiplier_estimate']['70'],m['executable_multiplier_estimate']['90'])
        self.assertAlmostEqual(settlement(dict(status='finalized',settlement_value_dollars='.42'),'yes'),.42)
        self.assertAlmostEqual(settlement(dict(status='finalized',settlement_value_dollars='.42'),'no'),.58)
        self.assertIsNone(settlement(dict(status='active',result='yes'),'yes'))

    def test_date_and_live_scope(self):
        self.assertEqual(event_day('KXNBAREB-26NOV05MIAGSW-XXX-2'),'2026-11-05')
        r=leg(1);r['certification']['mode']='live'
        self.assertEqual(evidence_ok(r,.85,ASOF),'certificate_scope_mismatch')

    def test_moneyline_needs_explicit_native_scope_without_invented_line(self):
        r=leg(1);r.update(kind='ML',market='ML',line=None)
        r['certification'].update(market='ML',strike_type='moneyline_no_numeric_strike')
        r['certification'].pop('min_line');r['certification'].pop('max_line')
        self.assertIsNone(admissible(r,ASOF))
        r['line']=0
        self.assertEqual(evidence_ok(r,.85,ASOF),'certificate_moneyline_strike_scope_mismatch')
        r['line']=None;r['certification'].pop('strike_type')
        self.assertEqual(evidence_ok(r,.85,ASOF),'certificate_moneyline_strike_scope_mismatch')

    def test_legacy_document_has_exact_root_and_required_leg_fields(self):
        d=document([leg(1),leg(2)])
        self.assertEqual(set(d),{'prod_ask','legs'});self.assertAlmostEqual(d['prod_ask'],.81)
        for r in d['legs']:
            self.assertTrue(all(k in r for k in ('ticker','event','player','team','leg','game','start_utc','sport','p','price')))
        with self.assertRaises(ValueError):document([])


if __name__=='__main__':unittest.main()
