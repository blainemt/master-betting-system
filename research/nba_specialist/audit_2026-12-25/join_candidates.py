#!/usr/bin/env python3
"""Read-only join of Dec 25 candidate legs (slate planner pool + filled-ticket legs) to the 12:49 PM PT forward-logger ladder
and the archived pregame forecasts. Writes audit_legs.json / audit_legs.csv next to this script. No DB access."""
import json, csv, os, collections
ROOT = '/workspace/master-betting'
HERE = os.path.dirname(os.path.abspath(__file__))
FL = ROOT + '/research/nba_specialist/forward_logger'
L = [json.loads(x) for x in open(FL + '/logs/2026-12-25/ladder.jsonl')]
idx = {(r['ticker'], r['side']): r for r in L}
pool = list(csv.DictReader(open(ROOT + '/research/slate_planner/2026-12-25_leg_pool.csv')))
rows = [json.loads(l) for l in open(ROOT + '/data/real_kalshi_combos.jsonl') if l.strip()]
filled = {}
for r in rows:
    if r.get('event') != 'combo_fill' or r.get('slate_date') != '2026-12-25':
        continue
    for lg in r.get('legs') or []:
        k = (lg['ticker'], lg.get('side'))
        e = filled.setdefault(k, dict(lg, tickets=[]))
        e['tickets'].append(r.get('tag'))
preds = {}
for tag in ['0300', '2308', '0745', '1015', '1245']:
    d = json.load(open(ROOT + f'/data/predictions/nba_2026-12-25_{tag}.json'))
    preds[tag] = {v['display'].lower(): v for v in d['players'].values()}

def pstat(tag, player):
    v = preds[tag].get(player.lower())
    if not v:
        return None, None
    m = v['markets'].get('player_points', {})
    return v.get('injury_status'), round(m.get('mean', 0), 2)

out = []
keys = {}
for r in pool:
    t, s = r['leg_id'].split('|')
    keys[(t, s)] = {'in_pool': True}
for k in filled:
    keys.setdefault(k, {'in_pool': False})
for (t, s), meta in keys.items():
    lad = idx.get((t, s))
    pr = next((r for r in pool if r['leg_id'] == f'{t}|{s}'), None)
    fl = filled.get((t, s))
    base = lad or {}
    player = base.get('player') or (pr or {}).get('player') or (fl or {}).get('player')
    rec = {
        'ticker': t, 'side': s, 'player': player,
        'team': base.get('team') or (pr or {}).get('team') or (fl or {}).get('team'),
        'game': base.get('game') or (fl or {}).get('game') or (pr or {}).get('game'),
        'market': base.get('market') or (pr or {}).get('market') or (fl or {}).get('market'),
        'threshold': base.get('threshold') if lad else (fl or {}).get('threshold'),
        'in_pool_1155': bool(pr), 'pool_tier': (pr or {}).get('tier'),
        'filled_tickets': ','.join(sorted(set(fl['tickets']))) if fl else '',
        'pool_model_p_1015': float(pr['model_p']) if pr else None,
        'pool_cal_1015': float(pr['model_p_cal']) if pr else None,
        'pool_ask_1142': float(pr['kalshi_ask']) if pr and pr['kalshi_ask'] else None,
        'filled_cal_at_placement': (fl or {}).get('cal_p'),
        'filled_side_ask_at_placement': (fl or {}).get('side_ask'),
        'series': t.split('-')[0],
    }
    if lad:
        for k in ['ask', 'bid', 'raw_model_p', 'model_p', 'cal_p', 'cal_p_blend40', 'hist_n', 'hist_miss_rate', 'hist_mean',
                  'price_band', 'is_low_alt_yes', 'flag_drop_lowalt_yes_miss15', 'model_below_ask', 'flag_trap_miss_gt15',
                  'proj_min', 'pred_injury_status', 'own_status', 'is_starter', 'starter_status', 'has_qdtd_teammate',
                  'p_if_mate_out', 'p_mix', 'unmodeled_reason', 'serve_cap_excluded']:
            rec['now_' + k] = lad.get(k)
    for tag in ['0745', '1015', '1245']:
        st, mn = pstat(tag, player)
        rec[f'pred_{tag}_status'] = st
        rec[f'pred_{tag}_pts_mean'] = mn
    out.append(rec)
json.dump(out, open(HERE + '/audit_legs.json', 'w'), indent=1)
with open(HERE + '/audit_legs.csv', 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=list(out[0].keys()))
    w.writeheader(); w.writerows(out)
print('candidates', len(out), 'pool', sum(r['in_pool_1155'] for r in out), 'filled', sum(bool(r['filled_tickets']) for r in out))
print('with ladder', sum('now_ask' in r for r in out))
