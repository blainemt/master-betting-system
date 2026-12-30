#!/usr/bin/env python3
"""GB200-013 NHL E_live_state: discovery scan on live_states_preholdout.jsonl.
Research only. Reads derived research files read-only. Writes only in this work dir.
"""
import json, glob, math, csv, collections, os, statistics
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

BASE = '/workspace/master-betting/research'
OUT = os.path.dirname(os.path.abspath(__file__))
LIVE = f'{BASE}/gb200_zero_miss/inputs/live_states_preholdout.jsonl'
JOINED = sorted(glob.glob(f'{BASE}/live_game/capture/joined_ladder/2026-12-*.jsonl'))
BATCHES = sorted(glob.glob(f'{BASE}/live_game/capture/joined_ladder/batches_2026-12-*.jsonl'))

ET = ZoneInfo('America/New_York')
HOLDOUT_START = '2026-12-28'

# ---------- load discovery live states ----------
states = []
finals = {}
with open(LIVE) as f:
    for line in f:
        r = json.loads(line)
        if r.get('league') != 'nhl':
            continue
        if r.get('is_final'):
            finals[r['event_id']] = r
        elif r.get('status') == 'in' and r.get('period') is not None:
            states.append(r)

# ET slate date already supplied as date; validate against start_utc -> ET
disc = []
for r in states:
    ed = r.get('date')
    if ed is None:
        st = datetime.fromisoformat(r['start_utc'].replace('Z', '+00:00'))
        ed = st.astimezone(ET).strftime('%Y-%m-%d')
    if ed >= HOLDOUT_START:
        continue
    r['et_date'] = ed
    disc.append(r)

# dedupe exact repeated state snapshots within a game
seen = set()
ded = []
for r in disc:
    k = (r['event_id'], r['period'], r['sec_remaining'], r['home_score'], r['away_score'])
    if k in seen:
        continue
    seen.add(k)
    ded.append(r)

print('discovery in-state raw', len(disc), 'dedup', len(ded), 'events', len(set(x['event_id'] for x in ded)),
      'dates', len(set(x['et_date'] for x in ded)))
print('finals total', len(finals))
missing = sorted(set(x['event_id'] for x in ded) - set(finals))
print('events missing final', missing)

winner = {eid: ('home' if f['home_score'] > f['away_score'] else 'away') for eid, f in finals.items()}
final_margin = {eid: f['home_score'] - f['away_score'] for eid, f in finals.items()}

# attach outcome
for r in ded:
    m = r['margin_home']
    r['abs_margin'] = abs(m)
    r['lead_side'] = 'home' if m > 0 else ('away' if m < 0 else None)
    if r['lead_side'] is None:
        r['y'] = None
        r['y_by2'] = None
    else:
        w = winner.get(r['event_id'])
        r['y'] = 1 if w == r['lead_side'] else 0
        fm = final_margin.get(r['event_id'], 0)
        lm = fm if r['lead_side'] == 'home' else -fm
        r['y_by2'] = 1 if lm >= 2 else 0

# ---------- live spread price join (Dec 9-13 only) ----------
# build batch rung index
rungs_by_batch = {}
for bf in BATCHES:
    with open(bf) as f:
        for line in f:
            try:
                b = json.loads(line)
            except Exception:
                continue
            if b.get('league') == 'nhl':
                rungs_by_batch[b.get('batch_id')] = b.get('rungs') or []

# snapshot price lookup keyed by (event_id, fetched_at)
price_lookup = {}
for jf in JOINED:
    with open(jf) as f:
        for line in f:
            try:
                j = json.loads(line)
            except Exception:
                continue
            if j.get('league') != 'nhl':
                continue
            mk = j.get('markets') or {}
            sp = mk.get('SPREAD')
            if not sp:
                continue
            bid = sp.get('batch_id')
            rs = rungs_by_batch.get(bid)
            if not rs:
                continue
            # map team code -> rung line -1.5 (yes_ask), any line available
            by_team = collections.defaultdict(dict)
            for rg in rs:
                tk = rg.get('ticker') or ''
                suffix = tk.split('-')[-1] if '-' in tk else ''
                # suffix = team code + digit, e.g. BUF2, NJ5
                if len(suffix) >= 2 and suffix[-1].isdigit():
                    team = suffix[:-1]
                    by_team[team][rg.get('line')] = rg
            price_lookup[j.get('snap_id')] = {
                'age_s': sp.get('age_s'),
                'batch_ts': sp.get('batch_ts'),
                'by_team': by_team,
            }

def match_price(r):
    sid = f"{r['event_id']}|{r['fetched_at']}"
    p = price_lookup.get(sid)
    if not p:
        return None
    team = r['home_abbr'] if r['lead_side'] == 'home' else r['away_abbr']
    rs = p['by_team'].get(team)
    if not rs:
        return None
    # prefer -1.5 rung (win by 2+), else closest line to -1.5
    rg = rs.get(-1.5)
    if rg is None:
        lines = sorted(rs.keys())
        if not lines:
            return None
        rg = rs[min(lines, key=lambda x: abs(x + 1.5))]
    return {
        'ask': rg.get('yes_ask'),
        'bid': rg.get('yes_bid'),
        'line': rg.get('line'),
        'age_s': p['age_s'],
    }

for r in ded:
    r['price'] = match_price(r)

matched = [r for r in ded if r.get('price') and r['price'].get('ask') is not None]
fresh = [r for r in matched if (r['price'].get('age_s') or 9999) <= 180]
print('dedup rows with leading -1.5 spread price', len(matched), 'fresh<=180s', len(fresh))
print('price dates', collections.Counter(r['et_date'] for r in matched))

# ---------- folds (by date) ----------
dates = sorted(set(r['et_date'] for r in ded))
def fold_of(d):
    if d <= '2026-12-12':
        return 'F1'
    if d <= '2026-12-18':
        return 'F2'
    return 'F3'
for r in ded:
    r['fold'] = fold_of(r['et_date'])

# ---------- variant grid ----------
variants = []
def add_variant(period_label, pmin, pmax, margin_op, margin_val, tlo, thi):
    name = f"{period_label}|margin{margin_op}{margin_val}|t[{tlo},{thi}]"
    def pred(r):
        if r['period'] < pmin or r['period'] > pmax:
            return False
        if r['lead_side'] is None:
            return False
        if margin_op == '>=':
            if r['abs_margin'] < margin_val: return False
        elif margin_op == '==':
            if r['abs_margin'] != margin_val: return False
        elif margin_op == '>=':
            pass
        if not (tlo <= r['sec_remaining'] <= thi):
            return False
        return True
    variants.append({'id': len(variants)+1, 'name': name, 'period_label': period_label,
                     'pmin': pmin, 'pmax': pmax, 'margin_op': margin_op, 'margin_val': margin_val,
                     'tlo': tlo, 'thi': thi, 'pred': pred})

p3_bins = [(0,60),(0,120),(0,180),(0,300),(0,420),(0,600),(0,900),(0,1200),
           (120,300),(300,600),(600,900),(900,1200)]
p2_bins = [(1200,2400),(1200,1500),(1500,1800),(1800,2100),(2100,2400)]
for op, val in [('>=',1),('>=',2),('>=',3),('>=',4),('==',1),('==',2),('==',3),('>=',4)]:
    # dedupe >=4 duplicated
    pass
margin_rules = [('>=',1),('>=',2),('>=',3),('>=',4),('==',1),('==',2),('==',3)]
for op, val in margin_rules:
    for tlo, thi in p3_bins:
        add_variant('P3', 3, 3, op, val, tlo, thi)
for op, val in margin_rules:
    for tlo, thi in p2_bins:
        add_variant('P2', 2, 2, op, val, tlo, thi)
add_variant('OT', 4, 5, '>=', 1, 0, 400)
add_variant('P4', 4, 4, '>=', 1, 0, 300)

def cluster_se(rows):
    # rows have y; cluster by event_id, snapshot-level mean
    n = len(rows)
    if n == 0: return 0.0
    p = sum(r['y'] for r in rows) / n
    by = collections.defaultdict(list)
    for r in rows:
        by[r['event_id']].append(r['y'] - p)
    G = len(by)
    if G < 2 or n == 0: return 0.0
    s = sum((sum(v))**2 for v in by.values())
    var = (G / (G - 1.0)) * s / (n * n)
    return math.sqrt(max(var, 0.0))

def norm_sf(z):
    return 0.5 * math.erfc(z / math.sqrt(2.0))

ledger = []
for v in variants:
    sel = [r for r in ded if v['pred'](r) and r['y'] is not None]
    n = len(sel)
    if n == 0:
        ledger.append({**{k:v[k] for k in ['id','name','period_label','margin_op','margin_val','tlo','thi']},
                       'n_snap':0,'n_games':0,'n_dates':0,'hit':'','hit_by2':'','price_proxy':'','price_n':0,
                       'cluster_se':'','p_cluster':'','p_cons':'','q_bh':'','bonf_pass':False,'fold_stats':'','fold_stable':False})
        continue
    G = len(set(r['event_id'] for r in sel))
    hit = sum(r['y'] for r in sel) / n
    se = cluster_se(sel)
    z = (hit - 0.97) / se if se > 0 else None
    p_cluster = norm_sf(z) if z is not None else None
    # conservative all-hit/near-boundary p using games as effective n
    k = sum(r['y'] for r in sel)
    # exact-ish binomial tail vs p0=0.97 with n=G using per-game mean? use snap k and effective n=G scaled
    # conservative: use game-level independent trials with game mean as success prob; if all hits, 0.97^G
    if k == n:
        p_cons = 0.97 ** G
    else:
        # use cluster SE if >0, else binomial with n=G
        if se > 0:
            p_cons = norm_sf(z)
        else:
            p_cons = 0.97 ** G
    # folds
    fstats = {}
    for fold in ['F1','F2','F3']:
        fs = [r for r in sel if r['fold'] == fold]
        if fs:
            fstats[fold] = {'n': len(fs), 'games': len(set(r['event_id'] for r in fs)),
                            'hit': round(sum(r['y'] for r in fs) / len(fs), 4)}
    valid_folds = [f for f, s in fstats.items() if s['games'] >= 5]
    fold_stable = bool(len(valid_folds) >= 2 and all(fstats[f]['hit'] >= 0.97 for f in valid_folds))
    # price
    pr = [r['price']['ask'] for r in sel if r.get('price') and r['price'].get('ask') is not None and (r['price'].get('age_s') or 9999) <= 600]
    pr180 = [r['price']['ask'] for r in sel if r.get('price') and r['price'].get('ask') is not None and (r['price'].get('age_s') or 9999) <= 180]
    y2 = [r['y_by2'] for r in sel if r.get('y_by2') is not None]
    ledger.append({
        'id': v['id'], 'name': v['name'], 'period_label': v['period_label'],
        'margin_op': v['margin_op'], 'margin_val': v['margin_val'], 'tlo': v['tlo'], 'thi': v['thi'],
        'n_snap': n, 'n_games': G, 'n_dates': len(set(r['et_date'] for r in sel)),
        'hit': round(hit, 4),
        'hit_by2': round(sum(y2)/len(y2), 4) if y2 else '',
        'price_proxy': round(statistics.mean(pr), 4) if pr else '',
        'price_proxy_n': len(pr),
        'price_proxy_fresh180': round(statistics.mean(pr180), 4) if pr180 else '',
        'price_proxy_fresh180_n': len(pr180),
        'cluster_se': round(se, 4), 'p_cluster': round(p_cluster, 5) if p_cluster is not None else '',
        'p_cons': round(p_cons, 6), 'fold_stats': json.dumps(fstats, sort_keys=True),
        'fold_stable': fold_stable,
        'pass97': bool(hit >= 0.97),
    })

# BH on p_cons among variants with n>0
tested = [x for x in ledger if x['n_snap'] > 0 and x['p_cons'] != '']
m = len(tested)
order = sorted(tested, key=lambda x: x['p_cons'])
prev = 1.0
for i in range(m - 1, -1, -1):
    rank = i + 1
    q = min(prev, order[i]['p_cons'] * m / rank)
    order[i]['q_bh'] = round(q, 6)
    prev = q
for x in ledger:
    if 'q_bh' not in x:
        x['q_bh'] = ''
    x['bh_pass'] = bool(x['q_bh'] != '' and float(x['q_bh']) <= 0.10)
    x['bonf_pass'] = bool(x['p_cons'] != '' and float(x['p_cons']) <= 0.05 / max(m, 1))

# write ledger
fields = ['id','name','period_label','margin_op','margin_val','tlo','thi','n_snap','n_games','n_dates',
          'hit','hit_by2','price_proxy','price_proxy_n','price_proxy_fresh180','price_proxy_fresh180_n',
          'cluster_se','p_cluster','p_cons','q_bh','bh_pass','bonf_pass','fold_stable','fold_stats','pass97']
with open(f'{OUT}/discovery_variant_ledger.csv', 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=fields)
    w.writeheader()
    for x in ledger:
        w.writerow({k: x.get(k, '') for k in fields})

# summary
pass97 = [x for x in ledger if x.get('pass97') and x['n_snap'] > 0]
print('\nvariant count', len(variants), 'm nonempty', m)
print('pass97 (hit>=.97) variants', len(pass97))
print('bh_pass', sum(1 for x in ledger if x.get('bh_pass')), 'bonf_pass', sum(1 for x in ledger if x.get('bonf_pass')))
print('fold_stable & pass97 & n_games>=10:')
for x in sorted([x for x in pass97 if x['fold_stable'] and x['n_games'] >= 10], key=lambda z: (-z['n_games'], z['name'])):
    print(x['name'], 'n', x['n_snap'], 'games', x['n_games'], 'hit', x['hit'], 'price', x['price_proxy'], 'p_cons', x['p_cons'], 'q', x['q_bh'], 'folds', x['fold_stats'])

meta = {
    'universe': {'raw_state_rows': len(disc), 'dedup_state_rows': len(ded),
                 'events': len(set(r['event_id'] for r in ded)),
                 'dates': len(set(r['et_date'] for r in ded)), 'date_min': dates[0], 'date_max': dates[-1],
                 'date_counts': dict(collections.Counter(r['et_date'] for r in ded)),
                 'fold_counts': {f: {'rows': sum(1 for r in ded if r['fold']==f),
                                     'events': len(set(r['event_id'] for r in ded if r['fold']==f)),
                                     'dates': sorted(set(r['et_date'] for r in ded if r['fold']==f))}
                                 for f in ['F1','F2','F3']}},
    'variant_count': len(variants), 'm_nonempty': m,
    'bh_pass_count': sum(1 for x in ledger if x.get('bh_pass')),
    'bonf_pass_count': sum(1 for x in ledger if x.get('bonf_pass')),
    'pass97_count': len(pass97),
    'price_matched_rows': len(matched), 'price_fresh180_rows': len(fresh),
    'price_matched_events': len(set(r['event_id'] for r in matched)),
    'price_dates': dict(collections.Counter(r['et_date'] for r in matched)),
}
with open(f'{OUT}/discovery_summary.json', 'w') as f:
    json.dump(meta, f, indent=2)
print('\nmeta written')
