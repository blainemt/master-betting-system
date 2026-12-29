"""Offline integrity and paired-evaluation tests; no native API requests."""
from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest

from research.megaparlay.common import digest
from research.megaparlay.compare_forward import evaluate, interim_quotes, loss, verify_receipt
from research.megaparlay.forward_recipe import check_replay, identity, match_forecasts
from research.megaparlay.grade_forward import grade_rows


def row(policy='maximum_probability', ticker='T', game='g1'):
    return dict(forecast_id=policy+'|'+game, policy=policy, ticker=ticker, event='E',
        game_id=game, sport='nba', market='TOTAL', kind='TOTAL', selection='yes', line=200.5,
        p=.96, raw_p=.89, price=.9, captured_at='2026-11-05T18:00:00Z',
        start_utc='2026-11-06T02:00:00Z', model_version=None, probability_source='frozen-CDF')


def bindings(rows):
    return {r['forecast_id']: dict(r, incumbent_p=r['p'], recovered_recipe_id='recipe1',
                                  raw_challenger_available=True) for r in rows}


def market(ticker='T', state='finalized', value='1'):
    return dict(ticker=ticker, event_ticker='E', status=state, settlement_value_dollars=value)


class RecipeTest(unittest.TestCase):
    def test_native_identity_probability_and_duplicate_tickers_fail_closed(self):
        r = row()
        self.assertEqual(match_forecasts([r], [r])['T']['p'], .96)
        for field, value in [('p', .98), ('raw_p', .9), ('line', 202.5), ('event', 'other'), ('market', 'ML')]:
            bad = dict(r, **{field: value})
            with self.assertRaises(ValueError):
                match_forecasts([r], [bad])
        with self.assertRaisesRegex(ValueError, 'Duplicate'):
            match_forecasts([r], [r, r])

    def test_replay_tolerance_never_changes_the_original_forecast(self):
        r = row(); saved = deepcopy(r)
        self.assertEqual(check_replay(r, r['p'], r['raw_p'])['p_absolute_error'], 0)
        self.assertEqual(r, saved)
        with self.assertRaisesRegex(ValueError, 'did not reproduce'):
            check_replay(r, .97, r['raw_p'])
        with self.assertRaisesRegex(ValueError, 'did not reproduce'):
            check_replay(r, r['p'], .91)
        with self.assertRaisesRegex(ValueError, 'did not reproduce'):
            check_replay(r, float('nan'), r['raw_p'])

    def test_fitted_artifact_or_recipe_code_change_changes_identity(self):
        a = dict(version='same-name', parameters=[1, 2], implementation_sha256={'a.py': 'a'})
        self.assertEqual(identity(a), identity(dict(reversed(list(a.items())))))
        self.assertNotEqual(identity(a), identity(dict(a, parameters=[1, 3])))
        self.assertNotEqual(identity(a), identity(dict(a, implementation_sha256={'a.py': 'b'})))

    def test_linked_receipt_checks_ledger_bytes_artifacts_and_evaluator(self):
        from research.megaparlay import compare_forward
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp); ledger = base/'ledger'; receipt = base/'receipt'
            ledger.mkdir(); receipt.mkdir(); rows = [row()]
            (ledger/'forecasts.json').write_text(json.dumps(rows))
            (ledger/'protocol.json').write_text('{}')
            bb = bindings(rows); recipe = dict(version='test-only', parameters=[1, 2])
            bb[rows[0]['forecast_id']]['recovered_recipe_id'] = identity(recipe)
            (receipt/'bindings.json').write_text(json.dumps(list(bb.values())))
            (receipt/'recipes.json').write_text(json.dumps({identity(recipe): recipe}))
            data = dict(original_ledger_sha256={n: digest(ledger/n) for n in ('forecasts.json', 'protocol.json')},
                artifact_sha256={n: digest(receipt/n) for n in ('bindings.json', 'recipes.json')},
                evaluation_code_sha256=digest(compare_forward.__file__))
            (receipt/'receipt.json').write_text(json.dumps(data))
            self.assertEqual(verify_receipt(rows, ledger, receipt)[1]['maximum_probability|g1']['ticker'], 'T')
            data['evaluation_code_sha256'] = 'not-the-original-evaluator'
            (receipt/'receipt.json').write_text(json.dumps(data))
            with self.assertRaisesRegex(ValueError, 'Evaluation code'):
                verify_receipt(rows, ledger, receipt)
            data['evaluation_code_sha256'] = digest(compare_forward.__file__)
            (receipt/'receipt.json').write_text(json.dumps(data))
            (receipt/'bindings.json').write_text('[]')
            with self.assertRaisesRegex(ValueError, 'artifact changed'):
                verify_receipt(rows, ledger, receipt)

    def test_pending_fractional_and_missing_pairs_are_not_binary_evidence(self):
        rr = [row(), row('maximum_log_edge', 'T2')]
        for markets in ({}, {'T': market(state='active')},
                        {'T': market(value='.5'), 'T2': market('T2')}):
            result = evaluate(rr, grade_rows(rr, markets), bindings(rr))
            self.assertEqual(result['distinct_physical_games'], 1)
            self.assertEqual(result['policy_records'], 2)
            self.assertEqual(result['policy_pair_states'], {'unresolved_or_fractional_pair': 1})
            for c in result['calibration_comparisons']:
                if c['policy'] == 'maximum_probability':
                    self.assertEqual(c['binary_matched_games'], 0)
            self.assertIsNone(result['clv'])
            self.assertFalse(result['promoted'])

    def test_raw_calibration_comparison_uses_the_same_contract_outcome(self):
        rr = [row(), row('maximum_log_edge', 'T2')]
        result = evaluate(rr, grade_rows(rr, {'T': market(value='0'), 'T2': market('T2')}), bindings(rr))
        a = next(c for c in result['calibration_comparisons'] if c['policy'] == 'maximum_probability')
        self.assertLess(a['mean_raw_minus_incumbent']['log_loss'], 0)
        self.assertAlmostEqual(a['mean_raw_minus_incumbent']['brier'], .89**2-.96**2)
        self.assertEqual(result['policy_pairs'][0]['policy_binary_outcomes'],
            {'maximum_probability': 0, 'maximum_log_edge': 1})

    def test_cbb_already_calibrated_raw_and_other_recipes_never_pool(self):
        rr = [dict(row(), sport='cbb'), dict(row(game='g2'), sport='cbb')]
        bb = bindings(rr); bb[rr[0]['forecast_id']]['raw_challenger_available'] = False
        bb[rr[1]['forecast_id']]['recovered_recipe_id'] = 'different-model'
        result = evaluate(rr, grade_rows(rr, {'T': market()}), bb)
        self.assertEqual(len(result['calibration_comparisons']), 2)
        self.assertEqual(sorted(c['binary_matched_games'] for c in result['calibration_comparisons']), [0, 1])

    def test_changed_market_policy_pairs_and_inconsistent_shared_outcomes(self):
        rr = [row(), dict(row('maximum_log_edge', 'T2'), market='SPREAD')]
        result = evaluate(rr, grade_rows(rr, {'T': market(), 'T2': market('T2')}), bindings(rr))
        self.assertFalse(result['policy_pairs'][0]['same_market_family'])
        rr[1] = row('maximum_log_edge')
        gg = grade_rows(rr, {'T': market()}); gg[1]['y'] = 0; gg[1]['selected_settlement_value'] = 0
        with self.assertRaisesRegex(ValueError, 'inconsistent outcomes'):
            evaluate(rr, gg, bindings(rr))

    def test_interim_quotes_need_depth_valid_pregame_times_and_never_become_clv(self):
        rr = [row()]
        m = dict(market(state='active'), _retrieved_at='2026-11-05T19:00:00Z',
                 yes_ask_dollars='.92', yes_ask_size_fp='5')
        observed = interim_quotes(rr, {'T': m}, '2026-11-05T18:01:00Z')[0]
        self.assertAlmostEqual(observed['interim_ask_change'], .02)
        self.assertIsNone(observed['closing_line_value'])
        for change in (dict(yes_ask_size_fp='0'), dict(status='finalized'),
                       dict(_retrieved_at='2026-11-06T03:00:00Z'), dict(yes_ask_dollars='nan'),
                       dict(_retrieved_at='2026-11-05T17:00:00Z')):
            bad = interim_quotes(rr, {'T': dict(m, **change)}, '2026-11-05T18:01:00Z')[0]
            self.assertFalse(bad['active_pregame_quote_with_depth'])
            self.assertIsNone(bad['interim_ask_change'])


if __name__ == '__main__':
    unittest.main()
