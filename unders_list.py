"""Offline, append-only unders list. Never fetches quotes or places orders.

Dabble rows use captured payout-table break-even; they are paper reference
legs, not a priced Dabble ticket. Kalshi rows use captured contract asks.
"""
import argparse
import json
from collections import Counter
import logging
from datetime import datetime, timezone

import daily_top50 as d
import unders_tracking as tracking
from engine import blowout, parlay_rules as rules

TAG = 'list:unders'


from list_guard import safe_write


def registry_review(rows, now=None):
    """Final selected-population review; retains rejected comparator forecasts."""
    from research.calibration_registry.adapters import review
    return review(rows, 'unders_list', now)

def market_key(row):
    return f"{row['league']} · {str(row['market']).removeprefix('PROP:player_').replace('_', ' ')}"


def candidates(c, date, now):
    # Includes the existing scheduled pregame pick-log pool and frozen lists;
    # historical graded legs are evidence only, never today's placeable picks.
    pool = d.candidates(c, date, now)
    lo, hi = d.day_bounds(date)
    d.ensure(c)
    for snap in c.execute('SELECT rows_json,created_at FROM list_snapshots WHERE list_date=? AND tag<>? ORDER BY created_at', (date, TAG)):
        for row in json.loads(snap[0]):
            cap = row.get('frozen_at') or row.get('shown_at') or snap[1]
            start = row.get('start_utc')
            if start and lo <= start < hi and d._ts(cap) <= now < d._ts(start):
                pool.append(dict(row, shown_at=cap))
    latest = {}
    for row in pool:
        key = tuple(row.get(k) for k in ('league', 'event_id', 'player', 'market', 'selection', 'line', 'venue'))
        if key not in latest or row['shown_at'] > latest[key]['shown_at']:
            latest[key] = row
    from engine import injury_gate
    from engine.line_shift import annotate as annotate_line_shift
    return injury_gate.load(now).filter([annotate_line_shift(r) if r.get('venue') == 'Dabble' else r
                                         for r in latest.values()])


def build(c, date, now=None, diagnostic=False, extra_candidates=None):
    import top_lists as t
    now = now or datetime.now(timezone.utc)
    qualified = tracking.report(c)['qualifies']
    from engine import injury_gate
    injury = injury_gate.load(now)
    pool = injury.filter(candidates(c, date, now))
    if extra_candidates:
        from diagnostic_lists import _merge as _merge_diagnostic
        pool = injury.filter(_merge_diagnostic(pool, extra_candidates))
    excluded = Counter()
    readiness = dict(candidate_count=len(pool), under_candidates=sum(r.get('selection') == 'under' for r in pool), over_candidates=sum(r.get('selection') == 'over' for r in pool), qualifying_markets=len(qualified), qualifying_under_candidates=sum(r.get('selection') == 'under' and market_key(r) in qualified for r in pool))
    admitted = []
    for original in pool:
        r = dict(original)
        if r.get('selection') != 'under' or market_key(r) not in qualified:
            excluded['not an under in a qualifying market'] += 1
            continue
        if r.get('venue') not in ('Dabble', 'Kalshi'):
            excluded['unsupported venue'] += 1
            continue
        from engine.pregame import pregame
        if not pregame(r, now) or 'placed_in_game' in str(r.get('flags', '')):
            excluded['not pregame or in-game capture'] += 1
            continue
        p = rules.model_probability(r)
        if not rules._number(p) or not 0 < p <= 1:
            excluded['Model missing or outside (0, 1]'] += 1
            continue
        why = t.venue_eligibility(c, r, now)  # cached DB quotes only
        if why:
            excluded[why] += 1
            continue
        be, _, price_text, price_source = t.price_leg(r)
        be = be if rules._number(be) and 0 < be <= 1 else None
        market_implied = r.get('venue_implied')
        market_implied = market_implied if rules._number(market_implied) and 0 < market_implied <= 1 else None
        comparison = be if be is not None else market_implied
        from engine import cal_blend, gap_trust, matchup_terms
        mnv = r.get('market_nv') if rules._number(r.get('market_nv')) else r.get('fair_prob') if rules._number(r.get('fair_prob')) else None
        cal = cal_blend.cal_prob(p, mnv, 'under', r.get('league'), ctx=matchup_terms.ctx_from_row(r))
        r.update(cal_p=cal, market_nv_used=mnv, cal_gap=None if mnv is None else p - mnv)
        # Add receipts without relabelling raw Model as calibrated Model or
        # changing the ranking. Preserve an upstream repair comparator if set.
        if r.get('model_incumbent') is None:
            r['model_incumbent'] = p
        r['probability_provenance'] = dict(
            route='unders_list', displayed_field='cal_p', ranking_field='cal_p',
            input_probability=p, transformation='cal_blend',
            output_probability=cal, market_probability=mnv,
            model_version=r.get('model_version'), incumbent_field='model_incumbent',
            incumbent_semantics='upstream pre-repair probability when supplied; otherwise uncalibrated input')
        r['gap_trust'] = gap_trust.gap_trust(p, mnv, cal)
        r.update(hit_prob=p, p_model=p, model_p=p, ask=r.get('venue_price') if r['venue'] == 'Kalshi' else be,
                 break_even=be, market_implied=market_implied,
                 gap=None if comparison is None else p - comparison,
                 gap_source=price_source if be is not None else ('captured venue_implied' if market_implied is not None else None),
                 price_text=price_text, price_source=price_source,
                 venue_label='Kalshi · cached ask' if r['venue'] == 'Kalshi' else 'Dabble · frozen paper reference',
                 frozen_at=now.isoformat(), source_captured_at=r['shown_at'])
        r = blowout.annotate(r)
        if r.get('player'):
            r.update(rules.core_status(r, c, date))
            r['starter'] = r.get('pregame_starter')
        r['lineup_status'] = ('bench' if r.get('starter') is False or r.get('in_lineup') is False else
                              'confirmed_starter' if r.get('starter') is True and r.get('in_lineup') is True else 'unknown')
        ok, reasons = rules.admit(r, ranked=True, ranked_unders=True)
        if not ok:
            excluded.update(reasons)
            continue
        admitted.append(r)
    # A ranked board is not a joint ticket: ticket gates would reapply 89/90.
    # Wave27: rank by calibrated Model % (walk-forward validated engine.cal_blend), then raw Model %, then gap.
    selected = sorted(admitted, key=lambda r: (r.get('cal_p') if r.get('cal_p') is not None else r['hit_prob'], r['hit_prob'], r['gap'] if r['gap'] is not None else -1), reverse=True)
    from models.history_metadata import annotate
    rows = [annotate(dict(r, rank=i + 1)) for i, r in enumerate(selected)]
    if diagnostic:
        from diagnostic_lists import mark_diagnostic
        rows = mark_diagnostic(rows)
        registry_rejected = []
    else:
        rows, registry_rejected = registry_review(rows, now)
    participation_counts = Counter(
        r.get('lineup_status', 'unknown') for r in admitted if r.get('league') == 'nhl')
    readiness['nhl_participation_counts'] = dict(participation_counts)
    if participation_counts.get('unknown'):
        logging.getLogger(__name__).warning(
            'ranked Less NHL unknown participation date=%s count=%s', date, participation_counts['unknown'])
    readiness['reason_counts'] = dict(no_candidates=int(not pool), overs_only_pool=int(bool(pool) and readiness['over_candidates'] == len(pool)), qualification_blocked=readiness['under_candidates'] - readiness['qualifying_under_candidates'])
    readiness.update(admitted_candidates=len(admitted), selected_rows=len(rows), excluded=dict(excluded))
    empty_reason = None
    if not rows:
        if not qualified:
            empty_reason = 'Zero qualifying markets; candidates inspected for readiness only; eligibility was not evaluated.'
        elif not pool:
            empty_reason = 'Zero pregame candidates from pick_log and frozen lists for this date.'
        else:
            empty_reason = 'Zero candidates passed ranked eligibility gates: ' + json.dumps(dict(excluded), sort_keys=True)
    if not rows and readiness['reason_counts']['overs_only_pool']:
        empty_reason += ' Candidate pool is overs-only; no under contracts captured.'
    empty_reason = d.registry_empty_reason(dict(rows=rows, registry_rejected=registry_rejected)) or empty_reason
    list_tag = TAG
    if diagnostic:
        from diagnostic_lists import UNCERTIFIED
        list_tag = 'diagnostic:unders:all'
        if not rows:
            empty_reason = empty_reason or 'No diagnostic unders after eligibility filters.'
    return dict(registry_rejected=registry_rejected, readiness=readiness, empty_reason=empty_reason, tag=list_tag, kind='unders', date=date, generated_at=now.isoformat(), certified=not diagnostic, diagnostic=bool(diagnostic), rows=rows,
                considered=len(pool), excluded=dict(excluded),
                rules=dict(readiness_counts=readiness, qualification_rule=f'At least {tracking.QUALIFY_N} forward legs per market and Wilson lower hit-rate bound >= {tracking.QUALIFY_LO:.0%}.', empty_reason=empty_reason, qualifies=qualified, qualify_n=tracking.QUALIFY_N, qualify_lo=tracking.QUALIFY_LO,
                           source='offline pick_log + frozen lists; cached quotes only',
                           sort='Calibrated Model % (cal_blend, walk-forward validated) descending, then raw OUR Model %, then Model minus break-even (or venue implied) descending',
                           note='Ranked PAPER unders: unknown lineup allowed; confirmed bench excluded; strict HC unchanged. Model 80–89% has historical overconfidence and is not calibrated confidence. no hard 89% Model or 90c ask gate; large positive gaps are highlighted, not excluded. PAPER. Dabble break-even uses reference partners; no executable ticket quote. Joint/EV products are estimates.'))


def freeze(c, data):
    # Empty snapshots retain readiness; display_snapshot keeps populated evidence visible.
    return d.freeze(c, data)


def display_snapshot(snapshots):
    """Latest non-empty same-date evidence; empty readiness remains append-only."""
    return next((s for s in snapshots if s['rows']), snapshots[0] if snapshots else None)


def rebuild(c, date, now=None):
    """Cached-only helper, callable during the pregame window or for labeled replay."""
    data = build(c, date, now)
    if now is not None:
        data['rules']['replay_at'] = now.isoformat()
        data['rules']['replay_note'] = 'Historical cached pregame replay, not live availability or an archival reconstruction of all model inputs.'
    sid, version, created = freeze(c, data)
    snaps = d.snapshots(c, date, TAG)
    display = display_snapshot(snaps)
    # Preserve the UI-facing artifact when post-tip readiness becomes empty.
    if data['rows'] or not display or not display['rows']:
        path = d.ROOT / 'data' / 'lists' / f'unders_{date}.json'
        path.parent.mkdir(parents=True, exist_ok=True)
        safe_write(path, json.dumps(dict(data, snapshot_id=sid, version=version), indent=2, default=str) + '\n')
    return dict(data, snapshot_id=sid, version=version, created=created)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--date', default=datetime.now(d.PT).date().isoformat())
    ap.add_argument('--now', help='Frozen timezone-aware replay timestamp; cached evidence only')
    args = ap.parse_args()
    now = d._ts(args.now) if args.now else None
    if now is not None and now.tzinfo is None:
        ap.error('--now requires a timezone')
    import app
    with app.db() as c:
        data = rebuild(c, args.date, now)
    version = data['version']
    print(json.dumps(dict(date=args.date, version=version, rows=len(data['rows']),
                         qualifying_markets=list(data['rules']['qualifies']),
                         list_markets=sorted({market_key(r) for r in data['rows']}), excluded=data['excluded'])))


if __name__ == '__main__':
    main()
