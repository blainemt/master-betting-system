"""Offline settlement and uncertainty checks; no API or execution calls."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from research.megaparlay.grade_forward import grade_rows,summarize,verify_ledger
from research.megaparlay.common import digest
from research.megaparlay.selection_stress import stress


def forecast(i=1,policy='maximum_probability'):
    return dict(forecast_id=f'{policy}|g{i}',ticker=f'T{i}',event=f'E{i}',game_id=f'g{i}',
        policy=policy,sport='nba',market='total',probability_source='frozen-v1',
        model_version='v1',p=.95,price=.9,selection='yes')


class ForwardGradeTest(unittest.TestCase):
    def test_ledger_hash_and_decision_clock_are_checked_before_grading(self):
        with tempfile.TemporaryDirectory() as temp:
            folder=Path(temp);row=forecast()
            row.update(result=None,stake_dollars=0,certified=False,paper_only=True,
                start_utc='2026-11-06T00:00:00Z',captured_at='2026-11-05T18:00:00Z',model_generated='2026-11-05T17:00:00Z')
            protocol=dict(decision_asof='2026-11-05T18:01:00Z',sealed_at='2026-11-05T18:02:00Z',
                forecasts=1,independent_games=1,policies=[row['policy']])
            (folder/'forecasts.json').write_text(json.dumps([row]))
            (folder/'protocol.json').write_text(json.dumps(protocol))
            lock=dict(locked_at='2026-11-05T18:03:00Z',sha256={n:digest(folder/n) for n in ('forecasts.json','protocol.json')})
            self.assertEqual(len(verify_ledger(folder,lock)[1]),1)
            row['p']=.99;(folder/'forecasts.json').write_text(json.dumps([row]))
            with self.assertRaisesRegex(ValueError,'Locked ledger changed'):verify_ledger(folder,lock)
            lock['sha256']['forecasts.json']=digest(folder/'forecasts.json')
            lock['locked_at']='2026-11-06T01:00:00Z'
            with self.assertRaisesRegex(ValueError,'precede all selected games'):verify_ledger(folder,lock)

    def test_pending_missing_and_fractional_never_become_wins(self):
        rows=[forecast(i) for i in range(1,5)]
        markets={f'T{i}':dict(ticker=f'T{i}',event_ticker=f'E{i}',status=status,
            settlement_value_dollars=value,result=result) for i,status,value,result in [
                (1,'active','1','yes'),(2,'finalized','.42',None),(3,'finalized','1','yes')]}
        grades=grade_rows(rows,markets)
        self.assertEqual([r['state'] for r in grades],['pending','fractional','binary','missing'])
        result=summarize(grades);c=result['cells'][0]
        self.assertEqual((c['wins'],c['binary_games']),(1,1))
        self.assertEqual(c['fractional_values'],[.42])
        self.assertEqual(c['unknowns_and_fractionals_as_losses_sensitivity'],.25)
        self.assertIsNone(result['realized_pnl'])
        self.assertIsNone(result['clv'])

    def test_selected_no_side_and_exact_identity(self):
        r=forecast();r['selection']='no'
        m=dict(ticker='T1',event_ticker='E1',status='finalized',settlement_value_dollars='.42')
        self.assertAlmostEqual(grade_rows([r],{'T1':m})[0]['selected_settlement_value'],.58)
        m['event_ticker']='different'
        with self.assertRaises(ValueError):grade_rows([r],{'T1':m})

    def test_contradictory_final_binary_value_is_rejected(self):
        m=dict(ticker='T1',event_ticker='E1',status='finalized',settlement_value_dollars='0',result='yes')
        with self.assertRaises(ValueError):grade_rows([forecast()],{'T1':m})

    def test_policy_copies_and_model_families_remain_separate(self):
        a=forecast();b=forecast(policy='maximum_log_edge');c=forecast(2);c['probability_source']='other-version'
        result=summarize(grade_rows([a,b,c],{}))
        self.assertEqual(result['physical_games'],2)
        self.assertEqual(result['policy_copies'],3)
        self.assertEqual(len(result['cells']),3)

    def test_shared_parameter_stress_includes_uncertainty_at_100000_draws(self):
        rows=[dict(y=int(i<5),p=.94,date=f'd{i%3}') for i in range(7)]
        result=stress(rows,32,42)
        sim=result['jeffreys_shared_parameter']
        self.assertEqual(sim['simulations'],100000)
        self.assertLess(abs(sim['simulated_cash_rate']-sim['analytic_cash_rate']),.003)
        self.assertGreater(sim['analytic_cash_rate'],result['observed_rate_independence_scenario'])
        self.assertGreater(result['raw_model_independence_scenario'],result['observed_rate_independence_scenario']*1000)
        self.assertFalse(result['certified'])
        with self.assertRaises(ValueError):stress(rows,32,42,1000)

    def test_all_win_reference_retains_finite_uncertainty(self):
        rows=[dict(y=1,p=.93,date=f'd{i%4}') for i in range(9)]
        result=stress(rows,85,3)
        self.assertEqual(result['observed_rate_independence_scenario'],1)
        self.assertLess(result['wilson_endpoint_power_sensitivity'][0],.01)
        self.assertLess(result['jeffreys_shared_parameter']['analytic_cash_rate'],1)


if __name__=='__main__':unittest.main()
