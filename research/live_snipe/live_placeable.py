"""Offline live-state recomputation and admission audit. No network or execution clients.

python3 -m research.live_snipe.live_placeable [--scans PATH --finals PATH]
Historical scan timestamps are retained; missing freshness evidence is never synthesized.
"""
import argparse
import json
from collections import Counter
from pathlib import Path

from engine import parlay_rules
from research.live_snipe import live_state, select_combo


def recompute(row, state=None):
    """Rebuild from an explicit live snapshot, or archived contemporaneous fields.

    Archive adaptation assumes an in-progress observation for probability research
    only. It does not supply state/quote_ts evidence to the freshness gate.
    Finals must never be passed here.
    """
    r = dict(row)
    if r.get('kind') == 'game_line':
        if state is not None:
            r.update(rem_game=state.get('rem_game'), period=state.get('period'),
                     margin=state.get('margin'), cur=state.get('total') if r['stat'] == 'KXNBATOTAL' else state.get('lead_home'),
                     scan_ts=state.get('fetched_at'), state=state.get('state'))
        if any(live_state.number(r.get(k)) is None for k in ('rem_game', 'cur')):
            raise ValueError('Missing live game-line inputs')
        r['est_stale'] = False
        return r
    if state is None:
        remaining = live_state.number(r.get('rem_game'))
        if remaining is None:
            raise ValueError('Missing remaining game time')
        # No season/box possession baseline was archived: do not turn scoring
        # pace (pace_factor) into possession pace or import final metadata.
        state = dict(state='in', elapsed=48-remaining, rem_game=remaining,
                     players={r.get('player') or r.get('who'): {
                         r['stat']: r.get('cur'), 'mins': r.get('mins'),
                         'fouls': r.get('fouls'), 'starter': r.get('starter')}},
                     blowout_high=(r.get('margin', 0) >= 20 or
                                   (r.get('period', 0) >= 3 and r.get('margin', 0) >= 15)))
    else:
        r.update(scan_ts=state.get('fetched_at'), state=state.get('state'),
                 margin=state.get('margin'), period=state.get('period'))
    ps = live_state.player_state(r, state)
    p, flags = live_state.estimate_live_prop(r, state)
    r.update(p_model=p, est=p, live_estimated=True, est_stale=p is None,
             risk_flags=flags, starter=ps.get('starter'), fouls=ps.get('fouls'),
             blowout_high=state.get('blowout_high'), garbage_time=state.get('garbage_time'))
    if p is None:
        raise ValueError(','.join(flags))
    return r


def rebuild_snapshot(row):
    """For dry_run fixtures carrying actual source snapshots, never trust p_model."""
    return recompute(row, row['live_state']) if 'live_state' in row else dict(row)


def outcome(row, finals):
    box = finals.get(row['game'])
    if box is None:
        return None
    if row.get('kind') == 'game_line':
        scores = box['_score']
        if row['stat'] == 'KXNBATOTAL':
            hit = sum(scores.values()) > row['strike']
        else:
            team = ''.join(c for c in row['ticker'].split('-')[-1] if c.isalpha())
            if team not in scores:
                return None
            hit = scores[team] - next(v for k, v in scores.items() if k != team) > (row.get('strike') or 0)
    else:
        players = box['_players']
        player = players.get(str(row.get('aid'))) or next((p for p in players.values() if live_state.name(p['name']) == live_state.name(row.get('player') or row.get('who'))), None)
        if player is None:
            return None
        hit = player[row['stat']] >= row['strike']
    return int(not hit if row.get('side') == 'no' else hit)


def stats(rows, finals):
    first = {}
    for row in sorted(rows, key=lambda r: r['scan_ts']):
        first.setdefault((row['ticker'], row.get('side', 'yes')), row)
    hits = [outcome(r, finals) for r in first.values()]
    graded = [h for h in hits if h is not None]
    return dict(observations=len(rows), unique_legs=len(first), graded=len(graded),
                hits=sum(graded), hit_rate=sum(graded)/len(graded) if graded else None)


def audit(rows, finals):
    rows = list({(r['scan_ts'], r['ticker'], r.get('side', 'yes')): r for r in rows}.values())
    threshold, admitted = [], []
    failures = Counter()
    for row in rows:
        try:
            rebuilt = recompute(row)
            leg = select_combo.to_leg(rebuilt)
        except (ValueError, TypeError, KeyError) as exc:
            failures[str(exc)] += 1
            continue
        p, ask = leg['p'], leg['ask']
        if p >= .89 and 0 < ask <= .90 and p-ask <= .15+1e-12:
            threshold.append(rebuilt)
            if parlay_rules.admit(leg)[0]:
                admitted.append(rebuilt)
    return dict(input_observations=len(rows), recompute_failures=dict(failures),
                threshold=stats(threshold, finals), admitted=stats(admitted, finals),
                by_kind={kind: stats([r for r in admitted if ('game_line' if r.get('kind') == 'game_line' else 'prop') == kind], finals) for kind in ('prop', 'game_line')},
                freshness_evidence_observations=sum(r.get('state') == 'in' and r.get('quote_ts') is not None and r.get('est_stale') is False for r in admitted),
                readiness='NOT-READY',
                limitation='Historical admission is not fresh placeability; archive lacks independent quote/state freshness and RFQ evidence. One-night heuristic results are not calibration proof.')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--scans', type=Path, default=Path('data/live_snipe/scans_2026-10-21.jsonl'))
    parser.add_argument('--finals', type=Path, default=Path('data/live_snipe/finals_2026-10-21.json'))
    args = parser.parse_args(argv)
    print(json.dumps(audit([json.loads(s) for s in args.scans.read_text().splitlines() if s.strip()], json.loads(args.finals.read_text())), indent=2))


if __name__ == '__main__':
    main()
