#!/usr/bin/env python3
"""Build a 500–1000x *paper* Kalshi combo from verified normal-line candidates.

python3 build_normal_combo.py candidates.json --output combo.json

Input is a list (or {'candidates': [...]}) of dictionaries with player,
event_id, market, line, selection, model_p, ask (dollars), ticker,
is_main=True, main_line_source, captured_at, start_utc, state='pre',
board_verified=True, model_policy, calibration_status='validated'.
--research-only permits unpromoted probabilities, labelled as research.
No API calls, credentials, placement, database access, or imports of order code.
"""
import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import json
import math
from pathlib import Path


def instant(s):
    try:
        d = datetime.fromisoformat(s.replace('Z', '+00:00'))
        return d if d.tzinfo else None
    except (AttributeError, TypeError, ValueError):
        return None


def prepare(rows, asof, *, min_edge=.03, max_age_minutes=15, research_only=False):
    if asof.tzinfo is None:
        raise ValueError('asof must be timezone-aware')
    accepted = []; rejected = Counter(); seen = set()
    for source in rows:
        r = dict(source)
        if (r.get('prob_source') in ('market', 'market_implied', 'market_derived', 'market_blend')
                or 'market-implied fallback' in str(r.get('probability_source', '')).lower()):
            rejected['market_fallback_is_not_a_model'] += 1; continue
        p = r.get('model_p'); ask = r.get('ask')
        if (not isinstance(p, (int, float)) or not math.isfinite(p) or not 0 < p < 1
            or not isinstance(ask, (int, float)) or not math.isfinite(ask) or not 0 < ask < 1):
            rejected['missing_or_invalid_model_p_or_dollar_ask'] += 1; continue
        if r.get('is_main') is not True or not r.get('main_line_source'):
            rejected['normal_line_unverified'] += 1; continue
        if not .25 <= ask <= .75:
            rejected['price_outside_normal_line_range'] += 1; continue
        if not r.get('model_policy') or (not research_only and r.get('calibration_status') != 'validated'):
            rejected['unvalidated_model'] += 1; continue
        start, captured = instant(r.get('start_utc')), instant(r.get('captured_at'))
        if not start or not captured or not captured <= asof < start or r.get('state') != 'pre':
            rejected['not_verified_pregame'] += 1; continue
        if (asof-captured).total_seconds() > max_age_minutes*60:
            rejected['quote_too_old'] += 1; continue
        if r.get('board_verified') is not True or not all(r.get(k) for k in ('ticker', 'player', 'event_id', 'market')):
            rejected['missing_contract_identity'] += 1; continue
        if r.get('selection') not in ('over', 'under') or not isinstance(r.get('line'), (float, int)) or not math.isfinite(r['line']):
            rejected['invalid_exact_side_or_line'] += 1; continue
        if p-ask < min_edge:
            rejected['edge_below_floor'] += 1; continue
        key = (r['ticker'], r['selection'])
        if key in seen:
            rejected['duplicate_contract'] += 1; continue
        seen.add(key)
        r.update(edge=p-ask, log_cost=-math.log(ask), log_p=math.log(p),
                 player_key=r.get('player_key') or ' '.join(r['player'].lower().split()))
        accepted.append(r)
    return accepted, dict(rejected)


def search(rows, *, min_legs=8, max_legs=15, minimum=500., maximum=1000., max_per_event=2, beam=3000):
    """Deterministic bounded beam search. No outcome is read by this selector.

    This is a feasible-combo search, not an exact global optimizer. Keep diverse
    candidates per cost/count cell; enforce one player and bounded event exposure.
    """
    if not 1 <= min_legs <= max_legs or not 1 < minimum <= maximum:
        raise ValueError('invalid leg or multiplier range')
    if isinstance(max_per_event, bool) or not isinstance(max_per_event, int) or max_per_event < 1:
        raise ValueError('max_per_event must be a positive integer')
    lo, hi = math.log(minimum), math.log(maximum)
    rows = sorted(rows, key=lambda r: (-math.log(r['model_p']/r['ask']), r['ticker'], r['selection']))
    # State: log cost, log probability, candidate indices, player set, event counts.
    states = [(0., 0., (), frozenset(), {})]
    for i, r in enumerate(rows):
        added = []
        for cost, lp, ids, players, events in states:
            if (len(ids) >= max_legs or cost+r['log_cost'] > hi+1e-9
                or r['player_key'] in players or events.get(r['event_id'], 0) >= max_per_event):
                continue
            ev = dict(events); ev[r['event_id']] = ev.get(r['event_id'], 0)+1
            added.append((cost+r['log_cost'], lp+r['log_p'], ids+(i,), players | {r['player_key']}, ev))
        cells = defaultdict(list)
        for s in states+added:
            cells[(len(s[2]), int(s[0]/.06))].append(s)
        states = []
        for options in cells.values():
            states.extend(sorted(options, key=lambda s: (-(s[1]+s[0]), s[2]))[:6])
        if len(states) > beam:
            # Allocate across counts so short high-edge prefixes don't eliminate
            # the longer combinations needed for the requested payout range.
            by_count = defaultdict(list)
            for s in states:
                by_count[len(s[2])].append(s)
            states = [s for ss in by_count.values() for s in sorted(ss, key=lambda s: (-(s[1]+s[0]), s[2]))[:max(50, beam//(max_legs+1))]]
    feasible = [s for s in states if min_legs <= len(s[2]) <= max_legs and lo-1e-9 <= s[0] <= hi+1e-9]
    if not feasible:
        return None
    best = max(feasible, key=lambda s: (s[1]+s[0], -len(s[2]), s[2]))
    legs = [rows[i] for i in best[2]]
    joint = math.exp(best[1]); price = math.exp(-best[0]); mult = 1/price
    return dict(legs=legs, n_legs=len(legs), product_ask=price, indicative_gross_multiplier=mult,
                model_joint_p_independence=joint, model_roi_independence=joint/price-1,
                model_roi_with_5pct_stake_surcharge=joint/(price*1.05)-1,
                joint_probability_bounds=[max(0., sum(r['model_p'] for r in legs)-len(legs)+1), min(r['model_p'] for r in legs)],
                max_per_event=max_per_event, executable=False,
                price_note='Product of recorded single-leg asks; hypothetical payout, not a Kalshi combo RFQ quote. Fees and joint dependence require a separate quote/validation.')


def build(rows, asof, **kwargs):
    clean, rejections = prepare(rows, asof, min_edge=kwargs.pop('min_edge', .03),
            max_age_minutes=kwargs.pop('max_age_minutes', 15), research_only=kwargs.pop('research_only', False))
    combo = search(clean, **kwargs)
    return dict(status='paper_combo' if combo else 'no_feasible_combo', asof=asof.isoformat(),
                eligible_candidates=len(clean), rejections=rejections, combo=combo,
                reason=None if combo else 'Cannot meet payout, leg count, normal-line, price-edge and diversification constraints with these candidates.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('candidates', type=Path)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--as-of', help='ISO timestamp; defaults to current UTC')
    parser.add_argument('--research-only', action='store_true')
    parser.add_argument('--min-edge', type=float, default=.03)
    parser.add_argument('--max-age-minutes', type=float, default=15)
    parser.add_argument('--max-per-event', type=int, default=2)
    parser.add_argument('--one-leg-per-game', action='store_true', help='one physical event per ticket; can make payout target infeasible')
    args = parser.parse_args()
    payload = json.loads(args.candidates.read_text())
    rows = payload if isinstance(payload, list) else payload['candidates']
    asof = instant(args.as_of) if args.as_of else datetime.now(timezone.utc)
    if asof is None:
        parser.error('--as-of must be timezone-aware ISO time')
    result = build(rows, asof, min_edge=args.min_edge, max_age_minutes=args.max_age_minutes,
                   max_per_event=1 if args.one_leg_per_game else args.max_per_event, research_only=args.research_only)
    text = json.dumps(result, indent=2, allow_nan=False)+'\n'
    if args.output:
        args.output.write_text(text)
    else:
        print(text, end='')


if __name__ == '__main__':
    main()
