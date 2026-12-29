#!/usr/bin/env python3
"""CLA-180 prototype: clock-status stamp and shadow flags for placed Kalshi combo legs.

Research prototype only. It reads JSONL files and writes one JSONL file. It never opens a
database, never calls a trading API, and is not wired into any production path.

  python3 cla180_status_stamp.py --selftest
  python3 cla180_status_stamp.py --replay panel_units.jsonl --out shadow_replay.jsonl

Definitions (report section 8.1):
  lead_h              = (scheduled_start - placed_at) in hours; negative means the game had started
  status_at_placement = PRE_6H_PLUS | PRE | PRE_LAST_15MIN | LIVE_0_15MIN | LIVE_15_60MIN |
                        LIVE_60MIN_PLUS | UNKNOWN
  flags               = INPLAY_FIRST_HOUR  (status LIVE_0_15MIN or LIVE_15_60MIN, ask >= 0.80)
                        INPLAY_96_PLUS     (any LIVE status, ask >= 0.96)
                        LEDGER_LIVE_FLAG_MISMATCH (computed in-play but the ledger flag says not live, or the reverse)
  rule_status         = status of the rule that selected the leg, as of placed_at, from a register
"""
import argparse
import collections
import json
import math
import sys
from datetime import datetime, timedelta, timezone

SCHEMA = 'cla180.status_stamp.v1'
PT = timezone(timedelta(hours=-8))
SHRINK_K = 200.0
LIVE_STATUSES = ('LIVE_0_15MIN', 'LIVE_15_60MIN', 'LIVE_60MIN_PLUS')
RULE_STATES = ('UNVALIDATED', 'IN_PROGRESS', 'SHADOW', 'PROMOTED', 'REJECTED')


def status_from_lead(lead_h):
    if lead_h is None:
        return 'UNKNOWN'
    if lead_h >= 6:
        return 'PRE_6H_PLUS'
    if lead_h >= 0.25:
        return 'PRE'
    if lead_h >= 0:
        return 'PRE_LAST_15MIN'
    if lead_h >= -0.25:
        return 'LIVE_0_15MIN'
    if lead_h >= -1:
        return 'LIVE_15_60MIN'
    return 'LIVE_60MIN_PLUS'


def lead_hours(placed_at, sched_start):
    if placed_at is None or sched_start is None:
        return None
    return (sched_start - placed_at).total_seconds() / 3600.0


def flags_for(status, ask, ledger_live=None):
    out = []
    if ask is not None and status in ('LIVE_0_15MIN', 'LIVE_15_60MIN') and ask >= 0.80:
        out.append('INPLAY_FIRST_HOUR')
    if ask is not None and status in LIVE_STATUSES and ask >= 0.96:
        out.append('INPLAY_96_PLUS')
    if ledger_live is not None and status != 'UNKNOWN' and (status in LIVE_STATUSES) != bool(ledger_live):
        out.append('LEDGER_LIVE_FLAG_MISMATCH')
    return out


def rule_status(rule_id, register, placed_at):
    """register: {rule_id: [(iso_ts, state), ...]}; returns the last state at or before placed_at."""
    hist = sorted(register.get(rule_id, []))
    state = 'UNVALIDATED'
    for ts, st in hist:
        if st not in RULE_STATES:
            raise ValueError('bad rule state ' + str(st))
        if datetime.fromisoformat(ts) <= placed_at:
            state = st
    return state


def _logit(p):
    p = min(max(p, 0.005), 0.995)
    return math.log(p / (1 - p))


def _sig(x):
    return 1 / (1 + math.exp(-x))


def fit_shifts(rows):
    """Shrunk logit shift of the ask per status cell, fitted on the rows given (earlier dates only)."""
    n = len(rows)
    ys = sum(r['y'] for r in rows) / n
    xs = sum(r['a'] for r in rows) / n
    pooled = _logit(ys) - _logit(xs)
    cells = collections.defaultdict(lambda: [0, 0.0, 0.0])
    for r in rows:
        c = cells[r['status']]
        c[0] += 1
        c[1] += r['y']
        c[2] += r['a']
    shifts = {}
    for k, (cn, sy, sx) in cells.items():
        shifts[k] = _logit((sy + SHRINK_K * ys) / (cn + SHRINK_K)) - _logit((sx + SHRINK_K * xs) / (cn + SHRINK_K))
    return pooled, shifts


def stamp(leg, shifts=None, pooled=0.0):
    st = status_from_lead(leg.get('lead'))
    a = leg.get('a')
    p_shadow = None
    if a is not None and shifts is not None:
        p_shadow = round(_sig(_logit(a) + shifts.get(st, pooled)), 4)
    return {
        'schema': SCHEMA, 'slate_date': leg.get('d'), 'ticket_id': leg.get('tk'), 'leg_ticker': leg.get('m'), 'side': leg.get('s'),
        'series': leg.get('ser'), 'sport': leg.get('sp'), 'leg_class': leg.get('cl'), 'ask': a, 'width': leg.get('w'),
        'placed_at_pt': leg.get('pl'), 'lead_h': None if leg.get('lead') is None else round(leg['lead'], 3),
        'status_at_placement': st, 'flags': flags_for(st, a, leg.get('live')), 'p_ask': a, 'p_shadow': p_shadow,
        'enforced': False, 'result': leg.get('y'),
    }


def selftest():
    t0 = datetime(2026, 12, 26, 17, 23, tzinfo=PT)
    assert status_from_lead(None) == 'UNKNOWN'
    assert status_from_lead(7) == 'PRE_6H_PLUS'
    assert status_from_lead(2) == 'PRE'
    assert status_from_lead(0.1) == 'PRE_LAST_15MIN'
    assert status_from_lead(-0.1) == 'LIVE_0_15MIN'
    assert status_from_lead(-0.5) == 'LIVE_15_60MIN'
    assert status_from_lead(-2) == 'LIVE_60MIN_PLUS'
    assert abs(lead_hours(t0, datetime(2026, 12, 26, 19, 29, tzinfo=PT)) - 2.1) < 1e-9
    assert lead_hours(t0, datetime(2026, 12, 26, 17, 0, tzinfo=PT)) < 0
    assert flags_for('LIVE_15_60MIN', 0.93) == ['INPLAY_FIRST_HOUR']
    assert flags_for('LIVE_60MIN_PLUS', 0.97) == ['INPLAY_96_PLUS']
    assert flags_for('PRE', 0.97) == []
    assert flags_for('LIVE_0_15MIN', 0.79) == []
    assert flags_for('LIVE_0_15MIN', 0.90, ledger_live=False) == ['INPLAY_FIRST_HOUR', 'LEDGER_LIVE_FLAG_MISMATCH']
    reg = {'tail_total_boosters.nfl_margin12': [('2026-12-26T17:08:00-08:00', 'UNVALIDATED'), ('2026-12-26T17:23:06-08:00', 'IN_PROGRESS'), ('2026-12-26T17:49:40-08:00', 'REJECTED')]}
    assert rule_status('tail_total_boosters.nfl_margin12', reg, t0) == 'UNVALIDATED'
    assert rule_status('tail_total_boosters.nfl_margin12', reg, datetime(2026, 12, 26, 17, 30, tzinfo=PT)) == 'IN_PROGRESS'
    assert rule_status('tail_total_boosters.nfl_margin12', reg, datetime(2026, 12, 26, 18, 36, tzinfo=PT)) == 'REJECTED'
    assert rule_status('unknown.rule', reg, t0) == 'UNVALIDATED'
    rows = [{'status': 'PRE', 'y': 1, 'a': 0.92}] * 92 + [{'status': 'PRE', 'y': 0, 'a': 0.92}] * 8
    pooled, sh = fit_shifts(rows)
    assert abs(pooled) < 1e-9 and abs(sh['PRE']) < 1e-9
    s = stamp({'d': '2026-12-26', 'm': 'X', 's': 'no', 'a': 0.93, 'lead': -0.4, 'live': True, 'y': 1}, sh, pooled)
    assert s['status_at_placement'] == 'LIVE_15_60MIN' and s['flags'] == ['INPLAY_FIRST_HOUR'] and s['enforced'] is False
    print('selftest ok')


def replay(path, out):
    rows = [json.loads(l) for l in open(path)]
    for r in rows:
        r['status'] = status_from_lead(r.get('lead'))
    train = [r for r in rows if r['d'] <= '2026-12-25' and r.get('a') is not None and 0.90 <= r['a'] < 1 and r['status'] != 'UNKNOWN']
    pooled, shifts = fit_shifts(train)
    print('frozen fit on %d legs through Dec 25: pooled %.3f' % (len(train), pooled))
    for k in sorted(shifts):
        print('   shift %-16s %.3f' % (k, shifts[k]))
    agg = collections.defaultdict(lambda: [0, 0, 0.0, 0.0])
    with open(out, 'w') as fh:
        for r in rows:
            s = stamp(r, shifts, pooled)
            fh.write(json.dumps(s) + '\n')
            if s['ask'] is None or not (0.90 <= s['ask'] < 1):
                continue
            scope = 'holdout_dec26' if r['d'] == '2026-12-26' else 'history'
            keys = [scope + '|ALL', scope + '|' + ('FLAG_INPLAY_FIRST_HOUR' if 'INPLAY_FIRST_HOUR' in s['flags'] else 'no_flag')]
            if 'INPLAY_96_PLUS' in s['flags']:
                keys.append(scope + '|FLAG_INPLAY_96_PLUS')
            for k in keys:
                a = agg[k]
                a[0] += 1
                a[1] += r['y']
                a[2] += s['ask']
                a[3] += s['p_shadow']
    print('replay at ask 0.90+ (unique leg x lead bucket):')
    for k in sorted(agg):
        a = agg[k]
        print('   %-40s n %5d hit %.1f ask %.1f shadow p %.1f' % (k, a[0], 100 * a[1] / a[0], 100 * a[2] / a[0], 100 * a[3] / a[0]))
    print('wrote', out)


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--selftest', action='store_true')
    ap.add_argument('--replay')
    ap.add_argument('--out', default='shadow_replay.jsonl')
    a = ap.parse_args()
    if a.selftest:
        selftest()
    elif a.replay:
        replay(a.replay, a.out)
    else:
        ap.print_help()
        sys.exit(2)
