#!/usr/bin/env python3
"""Score frozen rules once on holdout live states (ET slate date >= 2026-12-28).
Reads research/live_game/capture/2026-12-28.jsonl and 2026-12-29.jsonl read-only.
"""
import json, glob, math, collections, os
from datetime import datetime
from zoneinfo import ZoneInfo

OUT = os.path.dirname(os.path.abspath(__file__))
ET = ZoneInfo('America/New_York')
HOLDOUT_START = '2026-12-28'
CAP = ['/workspace/master-betting/research/live_game/capture/2026-12-28.jsonl',
       '/workspace/master-betting/research/live_game/capture/2026-12-29.jsonl']

frozen = json.load(open(f'{OUT}/frozen_rules.json'))

states = []
finals = {}
bad = 0
for f in CAP:
    with open(f) as fh:
        for line in fh:
            try:
                r = json.loads(line)
            except Exception:
                bad += 1
                continue
            if r.get('league') != 'nhl':
                continue
            if r.get('is_final'):
                finals[r['event_id']] = r
            elif r.get('status') == 'in' and r.get('period') is not None:
                states.append(r)

# ET slate date from start_utc / fetched_at
for r in states:
    st = r.get('start_utc') or r.get('fetched_at')
    dt = datetime.fromisoformat(st.replace('Z', '+00:00')).astimezone(ET)
    r['et_date'] = dt.strftime('%Y-%m-%d')
    r['et_date_fetched'] = datetime.fromisoformat(r['fetched_at'].replace('Z', '+00:00')).astimezone(ET).strftime('%Y-%m-%d')

# holdout filter on ET slate date >= 2026-12-28
ho = [r for r in states if r['et_date'] >= HOLDOUT_START]
# dedupe exact state
seen = set(); ded = []
for r in ho:
    k = (r['event_id'], r['period'], r.get('clock_sec'), r.get('home_score'), r.get('away_score'), r.get('sec_remaining'))
    if k in seen: continue
    seen.add(k); ded.append(r)

print('holdout raw in-state', len(ho), 'dedup', len(ded), 'events', len(set(r['event_id'] for r in ded)),
      'dates', collections.Counter(r['et_date'] for r in ded), 'finals', len(finals))
missing = sorted(set(r['event_id'] for r in ded) - set(finals))
print('holdout events missing final', missing)

winner = {eid: ('home' if f['home_score'] > f['away_score'] else 'away') for eid, f in finals.items()}
final_margin = {eid: f['home_score'] - f['away_score'] for eid, f in finals.items()}

for r in ded:
    m = r.get('margin_home')
    if m is None:
        m = (r.get('home_score') or 0) - (r.get('away_score') or 0)
    r['margin_home'] = m
    r['abs_margin'] = abs(m)
    r['lead_side'] = 'home' if m > 0 else ('away' if m < 0 else None)
    # sec_remaining: prefer field, else derive from period/clock
    sr = r.get('sec_remaining')
    if sr is None:
        cs = r.get('clock_sec')
        p = r.get('period') or 0
        if cs is not None:
            sr = (3 - p) * 1200 + cs if p <= 3 else cs
        else:
            sr = None
    r['sec_rem'] = sr
    if r['lead_side'] is None or r['event_id'] not in winner:
        r['y'] = None; r['y_by2'] = None
    else:
        w = winner[r['event_id']]
        r['y'] = 1 if w == r['lead_side'] else 0
        fm = final_margin[r['event_id']]
        lm = fm if r['lead_side'] == 'home' else -fm
        r['y_by2'] = 1 if lm >= 2 else 0

print('holdout sec_rem missing', sum(1 for r in ded if r['sec_rem'] is None))

def match_rule(rule, r):
    period = r.get('period')
    if period is None or r['lead_side'] is None or r['sec_rem'] is None:
        return False
    pl = rule['period_label']
    if pl == 'P3' and period != 3: return False
    if pl == 'P2' and period != 2: return False
    if pl == 'OT' and period < 4: return False
    if pl == 'P4' and period != 4: return False
    a = r['abs_margin']
    if rule['margin_op'] == '>=' and a < rule['margin_val']: return False
    if rule['margin_op'] == '==' and a != rule['margin_val']: return False
    return rule['tlo'] <= r['sec_rem'] <= rule['thi']

def score(sel):
    if not sel:
        return {'n': 0, 'games': 0, 'dates': 0, 'hit': None, 'hit_by2': None, 'price': None, 'losses': 0}
    n = len(sel)
    k = sum(r['y'] for r in sel)
    y2 = [r['y_by2'] for r in sel if r['y_by2'] is not None]
    return {'n': n, 'games': len(set(r['event_id'] for r in sel)),
            'dates': len(set(r['et_date'] for r in sel)),
            'hit': round(k / n, 4),
            'hit_by2': round(sum(y2) / len(y2), 4) if y2 else None,
            'price': None, 'losses': n - k,
            'date_breakdown': {d: {'n': sum(1 for r in sel if r['et_date'] == d),
                                   'hit': round(sum(r['y'] for r in sel if r['et_date'] == d) / max(1, sum(1 for r in sel if r['et_date'] == d)), 4)}
                               for d in sorted(set(r['et_date'] for r in sel))}}

results = []
for rule in frozen['rules']:
    sel = [r for r in ded if match_rule(rule, r) and r['y'] is not None]
    sc = score(sel)
    # verdict
    if sc['n'] == 0:
        verdict = 'INCONCLUSIVE'
    else:
        # discovery hit >= .97 and holdout hit >= .97 and games >= 3
        disc_hit = rule['discovery']['hit']
        pbp_hit = rule['pbp_support']['hit']
        if sc['games'] >= 3 and sc['hit'] >= 0.97 and disc_hit >= 0.97 and pbp_hit >= 0.97 and rule['discovery']['fold_stable']:
            verdict = 'CONFIRMED'
        elif sc['games'] >= 3 and (sc['hit'] < 0.97 or pbp_hit < 0.97):
            verdict = 'NOT CONFIRMED'
        else:
            verdict = 'INCONCLUSIVE'
    results.append({'id': rule['id'], 'label': rule['label'], 'variant_name': rule['variant_name'],
                    'discovery': rule['discovery'], 'pbp_support': rule['pbp_support'],
                    'holdout': sc, 'verdict': verdict})

# combined policy
pol = frozen['combined_policy']
pol_sel = [r for r in ded if any(match_rule(rule, r) for rule in frozen['rules'] if rule['id'] in pol['rule_ids']) and r['y'] is not None]
pol_sc = score(pol_sel)
disc_hits = [rule['discovery']['hit'] for rule in frozen['rules'] if rule['id'] in pol['rule_ids']]
pbp_hits = [rule['pbp_support']['hit'] for rule in frozen['rules'] if rule['id'] in pol['rule_ids']]
pol_verdict = 'CONFIRMED' if (pol_sc['games'] >= 3 and pol_sc['hit'] is not None and pol_sc['hit'] >= 0.97 and min(pbp_hits) >= 0.97) else ('NOT CONFIRMED' if pol_sc['n'] > 0 and (pol_sc['hit'] < 0.97 or min(pbp_hits) < 0.97) else 'INCONCLUSIVE')
results.append({'id': pol['id'], 'label': 'union of discovery fold-stable 97%+ rules', 'variant_name': '+'.join(pol['rule_ids']),
                'discovery': {'hit': None, 'note': 'union'}, 'pbp_support': {'hit': min(pbp_hits), 'note': 'min component PBP hit'},
                'holdout': pol_sc, 'verdict': pol_verdict})

out = {'holdout_rows_total': len(states), 'holdout_dedup_rows': len(ded),
       'holdout_events_total_states': len(set(r['event_id'] for r in ded)),
       'holdout_events_finals': len(finals), 'bad_json_lines': bad,
       'holdout_et_dates': sorted(set(r['et_date'] for r in ded)),
       'results': results}
with open(f'{OUT}/holdout_eval.json', 'w') as f:
    json.dump(out, f, indent=2)

for res in results:
    h = res['holdout']
    print(f"{res['id']:22s} disc {res['discovery'].get('hit')} pbp {res['pbp_support'].get('hit')} "
          f"holdout n={h['n']} games={h['games']} hit={h['hit']} -> {res['verdict']}")
