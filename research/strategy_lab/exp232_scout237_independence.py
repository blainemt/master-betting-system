"""Exp 232: scout #237 leg-independence back-OOS on Oct 21-Dec 1 Kalshi near-tip ladders (Exp 229 extraction). PAPER, read-only.
Spec: exp232_SPEC_scout237_independence.md (hash in exp232_SHA256.txt)."""
import json, os, collections, datetime, math
import numpy as np
from zoneinfo import ZoneInfo
H = os.path.dirname(os.path.abspath(__file__)); PT = ZoneInfo('America/Los_Angeles')
D = json.load(open(os.path.join(H, 'exp229_data/neartip_snapshots.json')))['legs']
RES = {}
for l in open(os.path.join(H, 'exp229_data/event_results.jsonl')):
    try: e = json.loads(l)
    except Exception: continue
    for tk, m in (e.get('markets') or {}).items():
        if m.get('status') in ('finalized', 'settled') and m.get('result') in ('yes', 'no'): RES[tk] = m['result']
legs = []
cov = collections.Counter()
for s in D:
    cov['snap'] += 1
    tk = s['ticker']
    if tk not in RES: cov['no_result'] += 1; continue
    if not (0 < (s.get('lead_h') or -1) <= 6): cov['lead'] += 1; continue
    for side in ('yes', 'no'):
        b, a = s.get(f'{side}_bid'), s.get(f'{side}_ask')
        if b is None or a is None or a <= 0: continue
        mid = (a + b) / 2
        if 0.80 <= mid < 0.99:
            parts = tk.split('-'); prefix = tk.rsplit('-', 1)[0]
            token = parts[2] if len(parts) >= 4 else prefix
            st = datetime.datetime.fromisoformat(s['start_utc'].replace('Z', '+00:00')).astimezone(PT).date().isoformat()
            legs.append(dict(tk=tk, lg=s['league'], g=str(s['event_id']), d=st, m=mid, sp=a - b, y=1 if RES[tk] == side else 0,
                             pre=prefix, tok=token + '|' + str(s['event_id'])))
cov['legs'] = len(legs)
def pairsum(rows):
    r = np.array([x['y'] - x['m'] for x in rows]); y = np.array([x['y'] for x in rows], float); m = np.array([x['m'] for x in rows])
    f = lambda v: (v.sum() ** 2 - (v ** 2).sum()) / 2
    n = len(rows); return np.array([f(r), f(y), f(m), n * (n - 1) / 2])
def game_stats(L, exclude_key):
    G = collections.defaultdict(list)
    for x in L: G[x['g']].append(x)
    out = {}
    for g, rows in G.items():
        tot = pairsum(rows); sub = collections.defaultdict(list)
        for x in rows: sub[x[exclude_key]].append(x)
        for v in sub.values(): tot = tot - pairsum(v)
        out[g] = np.concatenate([tot, [sum(x['m'] * (1 - x['m']) for x in rows), len(rows)]])
    return out
def summarize(st, rng, reps=1000):
    keys = list(st); A = np.array([st[k] for k in keys]) if keys else np.zeros((0, 6))
    def stat(a):
        if a[:, 3].sum() <= 0: return None
        vx = a[:, 4].sum() / a[:, 5].sum(); return a[:, 0].sum() / a[:, 3].sum() / vx
    pt = stat(A) if len(keys) else None
    if pt is None or len(keys) < 2: return dict(n_groups=len(keys), corr=None)
    bs = [stat(A[rng.integers(0, len(keys), len(keys))]) for _ in range(reps)]; bs = [b for b in bs if b is not None]
    np_ = A[:, 3].sum()
    return dict(n_groups=len(keys), n_legs=int(A[:, 5].sum()), n_pairs=int(np_), corr=round(pt, 4), ci95=[round(float(np.percentile(bs, 2.5)), 4), round(float(np.percentile(bs, 97.5)), 4)],
                joint_hit_pct=round(100 * A[:, 1].sum() / np_, 2), product_mid_pct=round(100 * A[:, 2].sum() / np_, 2),
                joint_minus_product_pp=round(100 * (A[:, 1].sum() - A[:, 2].sum()) / np_, 2))
rng = np.random.default_rng(232)
R = dict(spec_sha256=open(os.path.join(H, 'exp232_SHA256.txt')).read().split()[0], coverage=dict(cov),
         date_min=min(x['d'] for x in legs), date_max=max(x['d'] for x in legs), n_dates=len({x['d'] for x in legs}),
         n_games=len({x['g'] for x in legs}), legs_by_league=dict(collections.Counter(x['lg'] for x in legs)),
         hit=round(float(np.mean([x['y'] for x in legs])), 4), mean_mid=round(float(np.mean([x['m'] for x in legs])), 4))
for name, L, key in [('M1', legs, 'pre'), ('V237a_strict', legs, 'tok'), ('V237b_spread_le6', [x for x in legs if x['sp'] <= 0.06 + 1e-9], 'pre')]:
    R[name] = {'all': summarize(game_stats(L, key), rng)}
    for lg in ('nba', 'nhl', 'nfl'): R[name][lg] = summarize(game_stats([x for x in L if x['lg'] == lg], key), rng)
Dg = collections.defaultdict(list)
for x in legs: Dg[x['d']].append(x)
dst = {}
for d, rows in Dg.items():
    tot = pairsum(rows); G = collections.defaultdict(list)
    for x in rows: G[x['g']].append(x)
    for v in G.values(): tot = tot - pairsum(v)
    dst[d] = np.concatenate([tot, [sum(x['m'] * (1 - x['m']) for x in rows), len(rows)]])
R['M2_cross_game_same_day'] = summarize(dst, rng)
days = []
for d, rows in sorted(Dg.items()):
    if len(rows) < 50: continue
    y = np.mean([x['y'] for x in rows]); m = np.mean([x['m'] for x in rows]); se = math.sqrt(m * (1 - m) / len(rows))
    days.append(dict(date=d, n=len(rows), n_games=len({x['g'] for x in rows}), hit_pct=round(100 * y, 2), mid_pct=round(100 * m, 2), diff_pp=round(100 * (y - m), 2), z=round(float((y - m) / se), 2)))
z2 = sum(x['z'] ** 2 for x in days); k = len(days)
try:
    from scipy.stats import chi2; p = float(chi2.sf(z2, k))
except Exception: p = None
R['M3_daily'] = dict(n_days=k, max_abs_z=max(abs(x['z']) for x in days), days_abs_z_gt3=[x for x in days if abs(x['z']) > 3], sum_z2=round(z2, 2), df=k, p_chi2=p,
                     note='binomial z ignores within-day leg dependence (ladders), so it overstates shocks if same-game corr > 0', days=days)
m1 = R['M1']['all']['corr']; m2 = R['M2_cross_game_same_day']; m3 = R['M3_daily']
rep = abs(m1) < 0.03 and m2['corr'] <= 0.01 and not m3['days_abs_z_gt3']
kill = (m2['corr'] > 0.01 and m2['ci95'][0] > 0) or bool(m3['days_abs_z_gt3'])
def adj(lg):
    s = R['M1'][lg]; return bool(s['corr'] is not None and s['corr'] >= 0.03 and s['ci95'][0] > 0 and s['n_groups'] >= 150)
R['verdict'] = dict(independence_replicates=bool(rep), independence_killed=bool(kill), nhl_adj_supported=adj('nhl'), nba_adj_supported=adj('nba'))
R['m'] = dict(m_start=3843, cells=18, m_new=3861)
json.dump(R, open(os.path.join(H, 'exp232_scout237_independence_results.json'), 'w'), indent=1, default=float)
print(json.dumps({k: v for k, v in R.items() if k != 'M3_daily'}, indent=1, default=float)); print(json.dumps({k: v for k, v in m3.items() if k != 'days'}, default=float))
