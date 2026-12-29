"""Evaluate locked policies and a predeclared same-contract calibration test.

Unresolved/scalar outcomes stay outside binary scores. Current quotes are
interim observations, never fills or CLV. No registry or execution imports.
"""
import argparse
from collections import Counter, defaultdict
import math
from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from research.megaparlay.common import digest, now, read, stamp, write
from research.megaparlay.grade_forward import grade_rows, verify_ledger


def recipe_identity(value):
    import hashlib
    import json
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'),
                                    allow_nan=False).encode()).hexdigest()


def loss(p, y):
    if not math.isfinite(p) or not 0 < p < 1 or y not in (0, 1):
        raise ValueError('Binary loss needs a valid probability and binary outcome')
    return dict(brier=(p-y)**2, log_loss=-y*math.log(p)-(1-y)*math.log1p(-p))


def verify_receipt(rows, ledger, receipt_dir):
    receipt_dir, ledger = Path(receipt_dir), Path(ledger)
    receipt = read(receipt_dir/'receipt.json')
    for name, expected in receipt['original_ledger_sha256'].items():
        if digest(ledger/name) != expected:
            raise ValueError('Receipt linked to a different original ledger')
    for name, expected in receipt['artifact_sha256'].items():
        if digest(receipt_dir/name) != expected:
            raise ValueError('Linked recipe artifact changed')
    if digest(__file__) != receipt['evaluation_code_sha256']:
        raise ValueError('Evaluation code differs from frozen receipt')
    bindings = read(receipt_dir/'bindings.json')
    recipes = read(receipt_dir/'recipes.json')
    if not recipes or any(recipe_identity(recipe) != rid for rid, recipe in recipes.items()):
        raise ValueError('Recipe identity does not match fitted parameters and implementation')
    by_id = {r['forecast_id']: r for r in bindings}
    if len(by_id) != len(bindings) or set(by_id) != {r['forecast_id'] for r in rows}:
        raise ValueError('Linked bindings do not match original forecast ids')
    for r in rows:
        b = by_id[r['forecast_id']]
        if b['recovered_recipe_id'] not in recipes:
            raise ValueError('Binding references an unknown probability recipe')
        if any(r[k] != b[k] for k in ('ticker', 'game_id', 'policy', 'sport', 'market', 'selection')) or (
                r['p'] != b['incumbent_p'] or r['raw_p'] != b['raw_p']):
            raise ValueError('Linked recipe changed original forecast identity/probability')
    return receipt, by_id


def evaluate(rows, grades, bindings):
    """Cohorts never pool sport/family/side/source or policies."""
    by_id = {g['forecast_id']: g for g in grades}
    if len(by_id) != len(grades) or set(by_id) != {r['forecast_id'] for r in rows}:
        raise ValueError('Grades do not cover exactly the locked forecasts')
    cohorts = defaultdict(list)
    for r in rows:
        g, b = by_id[r['forecast_id']], bindings[r['forecast_id']]
        if any(g.get(k) != r.get(k) for k in ('ticker', 'game_id', 'policy', 'sport', 'market', 'p')):
            raise ValueError('Grade identity differs from original forecast')
        key = tuple(r[k] for k in ('policy', 'sport', 'market', 'selection', 'probability_source')) + (b['recovered_recipe_id'],)
        cohorts[key].append((r, g, b))
    comparisons = []
    for key, rr in sorted(cohorts.items()):
        matched = [(r, g, b) for r, g, b in rr if b['raw_challenger_available'] and g['state'] == 'binary']
        scores = []
        for r, g, b in matched:
            a, z = loss(r['p'], g['y']), loss(b['raw_p'], g['y'])
            scores.append(dict(forecast_id=r['forecast_id'], game_id=r['game_id'],
                ticker=r['ticker'], y=g['y'], incumbent=a, raw=z,
                raw_minus_incumbent={k: z[k]-a[k] for k in a}))
        n = len(scores)
        comparisons.append(dict(policy=key[0], sport=key[1], market=key[2], side=key[3],
            probability_source=key[4], recovered_recipe_id=key[5],
            forecasts=len(rr), states=dict(Counter(g['state'] for _, g, _ in rr)),
            physical_games=len({r['game_id'] for r, _, _ in rr}),
            raw_challenger_records=sum(b['raw_challenger_available'] for _, _, b in rr),
            binary_matched_games=n, scores=scores,
            mean_raw_minus_incumbent={k: sum(s['raw_minus_incumbent'][k] for s in scores)/n if n else None
                                     for k in ('brier', 'log_loss')},
            interpretation='Negative loss delta favors raw on the exact same contract; no promotion from one slate.',
            certified=False))
    policies = ('maximum_probability', 'maximum_log_edge')
    games = defaultdict(dict)
    for r in rows:
        if r['policy'] not in policies or r['policy'] in games[r['game_id']]:
            raise ValueError('Expected one choice per policy and physical game')
        games[r['game_id']][r['policy']] = r
    pairs = []
    for gid, pp in sorted(games.items()):
        if set(pp) != set(policies):
            pairs.append(dict(game_id=gid, state='missing_policy_pair'))
            continue
        a, b = (pp[p] for p in policies)
        ga, gb = (by_id[r['forecast_id']] for r in (a, b))
        both_binary = ga['state'] == gb['state'] == 'binary'
        same_contract = a['ticker'] == b['ticker'] and a['selection'] == b['selection']
        if same_contract and (ga['state'] != gb['state'] or ga['selected_settlement_value'] != gb['selected_settlement_value']):
            raise ValueError('Same contract has inconsistent outcomes across policies')
        pairs.append(dict(game_id=gid, sport=a['sport'],
            state='binary_pair' if both_binary else 'unresolved_or_fractional_pair',
            same_contract=same_contract, same_market_family=a['market'] == b['market'],
            policy_contracts={p: pp[p]['ticker'] for p in policies},
            policy_states={p: by_id[pp[p]['forecast_id']]['state'] for p in policies},
            policy_binary_outcomes={p: by_id[pp[p]['forecast_id']]['y'] for p in policies},
            log_loss_max_edge_minus_max_probability=(loss(b['p'], gb['y'])['log_loss']-
                loss(a['p'], ga['y'])['log_loss']) if both_binary else None))
    return dict(calibration_comparisons=comparisons, policy_pairs=pairs,
        policy_pair_states=dict(Counter(r['state'] for r in pairs)),
        distinct_physical_games=len(games), policy_records=len(rows),
        note='Policy pairs may select different targets. Loss differences describe selection policies, not a controlled same-target forecast comparison. No policy trial counts are pooled.',
        promoted=False, certified=False, realized_pnl=None, clv=None, honest_hit_probability=None,
        stake_dollars=0, orders=0, rfqs=0)


def interim_quotes(rows, markets, decision_asof):
    observations = []
    for r in rows:
        m = markets.get(r['ticker'])
        at = stamp(m.get('_retrieved_at')) if m else None
        side = r['selection']
        ask = m.get(side+'_ask_dollars') if m else None
        try:
            ask = float(ask)
            valid = math.isfinite(ask) and 0 < ask < 1
        except (ValueError, TypeError):
            ask, valid = None, False
        depth = m.get(side+'_ask_size_fp') if m else None
        try:
            depth = float(depth)
            valid = valid and math.isfinite(depth) and depth >= 1
        except (ValueError, TypeError):
            depth, valid = None, False
        valid = bool(valid and at and stamp(r['captured_at']) <= stamp(decision_asof) < at < stamp(r['start_utc'])
                     and m.get('status') == 'active')
        observations.append(dict(forecast_id=r['forecast_id'], ticker=r['ticker'], side=side,
            original_ask=r['price'], original_quote_time=r['captured_at'],
            retrieved_at=at.isoformat() if at else None, observed_ask=ask, observed_ask_size=depth,
            active_pregame_quote_with_depth=valid,
            interim_ask_change=ask-r['price'] if valid else None,
            quote_kind='interim_observation', closing_line_value=None, fill_verified=False))
    return observations


def run(ledger, lock_path, receipt_dir, settlement_cache, out):
    ledger, out = Path(ledger), Path(out)
    if out.exists():
        raise ValueError('Use a new evaluation directory')
    protocol, rows = verify_ledger(ledger, read(lock_path))
    receipt, bindings = verify_receipt(rows, ledger, receipt_dir)
    if digest(lock_path) != receipt['original_lock_sha256']:
        raise ValueError('Original lock changed')
    markets = read(settlement_cache)
    result = evaluate(rows, grade_rows(rows, markets), bindings)
    result.update(marker='megaparlay_round_4', evaluated_at=now(),
        receipt_created_at=receipt['created_at'],
        analysis_frozen_before_all_games=receipt['analysis_frozen_before_all_games'],
        source_sha256={str(p): digest(p) for p in (Path(receipt_dir)/'receipt.json',
            ledger/'forecasts.json', ledger/'protocol.json', Path(lock_path), Path(settlement_cache))},
        evaluation_code_sha256=digest(__file__))
    write(out/'comparison.json', result)
    quotes = interim_quotes(rows, markets, protocol['decision_asof'])
    write(out/'interim_quotes.json', quotes)
    print(dict(physical_games=result['distinct_physical_games'],
        pairs=result['policy_pair_states'], calibration_cells=len(result['calibration_comparisons']),
        interim_quotes=sum(r['active_pregame_quote_with_depth'] for r in quotes), promoted=False), flush=True)
    return result


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--ledger', required=True)
    ap.add_argument('--lock', required=True)
    ap.add_argument('--receipt', required=True)
    ap.add_argument('--settlement-cache', required=True)
    ap.add_argument('--out', required=True)
    a = ap.parse_args()
    run(a.ledger, a.lock, a.receipt, a.settlement_cache, a.out)
