#!/usr/bin/env python3
"""CLA-190 test 1 (NBA): per-stat decay half-lives, walk-forward, plus real-leg test.
Read-only on existing extracts; writes JSON results beside this script."""
import json, re, math
import numpy as np, pandas as pd
R = '/workspace/master-betting/research/claude_architect/reports/'
OUT = R + 'CLA-190_scripts/'
def rd(p): return pd.DataFrame([json.loads(l) for l in open(p)])
def nk(s): return re.sub('[^a-z]', '', s.lower())
H = [2, 5, 10, 20, 40, 80]
STATS = ['pts', 'reb', 'ast', 'tpm']
box = rd(R + 'CLA-053_scripts/box_rows.jsonl')
box['k'] = box['k'].map(nk); box['d'] = box['dte'].str[:10]
box = box[box['min'] > 0].sort_values(['dte', 'g']).reset_index(drop=True)
lg = {s: box[s].sum() / box['min'].sum() for s in STATS}
PM = 60.0  # pseudo-minutes of league-rate prior
rows = []
for k, g in box.groupby('k', sort=False):
    g = g.sort_values('dte')
    mins = g['min'].values.astype(float); n = len(g)
    st = {s: g[s].values.astype(float) for s in STATS}
    gid = g['g'].values; dd = g['d'].values
    for i in range(n):
        rec = {'k': k, 'g': gid[i], 'd': dd[i], 'np': i, 'min': mins[i]}
        for s in STATS: rec[s] = st[s][i]
        if i >= 1:
            ago = np.arange(i, 0, -1).astype(float)
            for h in H:
                w = 0.5 ** ((ago - 1) / h)
                rec['m_%d' % h] = float((w * mins[:i]).sum() / w.sum())
                for s in STATS:
                    rec['%s_%d' % (s, h)] = float(((w * st[s][:i]).sum() + PM * lg[s]) / ((w * mins[:i]).sum() + PM))
        rows.append(rec)
F = pd.DataFrame(rows)
E = F[F['np'] >= 5].copy()
print('player-games', len(F), 'eval rows (>=5 prior games)', len(E), 'dates', E['d'].min(), E['d'].max())
def pdev(y, mu):
    mu = np.maximum(mu, 1e-6)
    return 2 * (np.where(y > 0, y * np.log(np.maximum(y, 1e-12) / mu), 0) - (y - mu))
dev = {}
for s in STATS:
    for hr in H:
        for hm in H:
            dev[(s, hr, hm)] = pdev(E[s].values, E['%s_%d' % (s, hr)].values * E['m_%d' % hm].values)
mae_min = dict((hm, np.abs(E['min'].values - E['m_%d' % hm].values)) for hm in H)
dts = E['d'].values
res = {'n_eval': int(len(E)), 'full_sample_mean_dev': {}, 'full_sample_min_mae': dict((str(h), round(float(mae_min[h].mean()), 3)) for h in H)}
for s in STATS:
    res['full_sample_mean_dev'][s] = dict(('%d/%d' % (hr, hm), round(float(dev[(s, hr, hm)].mean()), 4)) for hr in H for hm in H)
    best = min(((hr, hm) for hr in H for hm in H), key=lambda t: dev[(s, t[0], t[1])].mean())
    print(s, 'full-sample best (rate h, min h)', best, 'dev', round(dev[(s,) + best].mean(), 4),
          '| rate-h at hm=5:', dict((hr, round(dev[(s, hr, 5)].mean(), 4)) for hr in H),
          '| min-h at hr=40:', dict((hm, round(dev[(s, 40, hm)].mean(), 4)) for hm in H))
print('minutes MAE by half-life', res['full_sample_min_mae'])
E['wk'] = pd.to_datetime(E['d']).dt.strftime('%G-%V')
weeks = sorted(E['wk'].unique()); wkv = E['wk'].values
wf = dict((s, {'per_stat': [], 'global': [], 'fix10': [], 'fix80': [], 'wk': []}) for s in STATS)
choices = []
for wi, w in enumerate(weeks):
    if wi < 3: continue
    tr = wkv < w; te = wkv == w
    gbest = min(H, key=lambda h: sum(dev[(s, h, h)][tr].mean() / dev[(s, 10, 10)][tr].mean() for s in STATS))
    ch = {'wk': w, 'global': gbest}
    for s in STATS:
        b = min(((hr, hm) for hr in H for hm in H), key=lambda t: dev[(s, t[0], t[1])][tr].mean())
        ch[s] = list(b)
        wf[s]['per_stat'].append(dev[(s,) + b][te]); wf[s]['global'].append(dev[(s, gbest, gbest)][te])
        wf[s]['fix10'].append(dev[(s, 10, 10)][te]); wf[s]['fix80'].append(dev[(s, 80, 80)][te])
        wf[s]['wk'].append(np.full(int(te.sum()), wi))
    choices.append(ch)
res['wf'] = {}
for s in STATS:
    a = dict((k, np.concatenate(v)) for k, v in wf[s].items())
    for cmp_ in ['global', 'fix10', 'fix80']:
        d = a['per_stat'] - a[cmp_]
        cl = pd.Series(d).groupby(a['wk']).sum().values; C = len(cl)
        se = math.sqrt(C / (C - 1.0) * (cl ** 2).sum()) / len(d)
        res['wf'].setdefault(s, {'n': int(len(d)), 'weeks': C, 'dev_per_stat': round(float(a['per_stat'].mean()), 4)})
        res['wf'][s]['dev_' + cmp_] = round(float(a[cmp_].mean()), 4)
        res['wf'][s]['diff_vs_' + cmp_] = round(float(d.mean()), 5)
        res['wf'][s]['se_vs_' + cmp_] = round(se, 5)
        res['wf'][s]['weeks_better_vs_' + cmp_] = int((cl < 0).sum())
    print('WF', s, json.dumps(res['wf'][s]))
res['choices'] = choices
print('choices first', choices[0]); print('choices last', choices[-1])
# ---------------- real Kalshi NBA legs
P = rd(R + 'CLA-053_scripts/nba_panel_box.jsonl')
P['k'] = P['player'].map(nk)
print('panel rows', len(P), 'dup ticker/side', int(P.duplicated(['ticker', 'side']).sum()), 'markets', P['market'].value_counts().to_dict(), 'dates', P['dt'].min(), P['dt'].max(), P['dt'].nunique())
MK = {'player_points': ['pts'], 'player_rebounds': ['reb'], 'player_assists': ['ast'], 'player_threes': ['tpm'], 'player_points_rebounds_assists': ['pts', 'reb', 'ast']}
d0 = P['dt'].min(); tr0 = dts < d0
fz = dict((s, min(((hr, hm) for hr in H for hm in H), key=lambda t: dev[(s, t[0], t[1])][tr0].mean())) for s in STATS)
g0 = min(H, key=lambda h: sum(dev[(s, h, h)][tr0].mean() / dev[(s, 10, 10)][tr0].mean() for s in STATS))
print('frozen before', d0, 'per-stat', fz, 'global', g0, 'train rows', int(tr0.sum()))
res['frozen'] = {'date': d0, 'per_stat': dict((s, list(v)) for s, v in fz.items()), 'global': g0, 'n_train': int(tr0.sum())}
Fd = dict(((r['g'], r['k']), r) for r in F.to_dict('records'))
def proj(gid, k, market, mode):
    f = Fd.get((gid, k))
    if f is None or f['np'] < 5: return np.nan
    tot = 0.0
    for s in MK[market]:
        hr, hm = fz[s] if mode == 'ps' else (g0, g0)
        tot += f['%s_%d' % (s, hr)] * f['m_%d' % hm]
    return tot
P = P[P['market'].isin(list(MK))].copy()
P['m_ps'] = [proj(a, b, c, 'ps') for a, b, c in zip(P['gid'], P['k'], P['market'])]
P['m_g'] = [proj(a, b, c, 'g') for a, b, c in zip(P['gid'], P['k'], P['market'])]
n_before = len(P)
P = P.dropna(subset=['m_ps', 'mean', 'sd', 'ask', 'hit']).copy()
print('legs with features', len(P), 'of', n_before)
P['mid'] = np.where(P['bid'].notna(), (P['ask'] + P['bid']) / 2, P['ask'])
sg = np.where(P['side'] == 'yes', 1.0, -1.0)
P['s_prod'] = sg * (P['m_ps'] - P['mean']) / P['sd'].clip(lower=0.5)
P['s_inc'] = sg * (P['m_ps'] - P['m_g']) / P['sd'].clip(lower=0.5)
P[['dt', 'gid', 'k', 'market', 'thr', 'side', 'ask', 'bid', 'mid', 'cp', 'hit', 'mean', 'sd', 'm_ps', 'm_g', 's_prod', 's_inc']].to_json(OUT + 'nba_legs_hl.jsonl', orient='records', lines=True)
def lg_(p):
    p = np.clip(p, 0.005, 0.995); return np.log(p / (1 - p))
def fitb(y, off, x):
    b = 0.0
    for _ in range(30):
        p = 1 / (1 + np.exp(-(off + b * x))); g = ((y - p) * x).sum() - 0.01 * b; h = (p * (1 - p) * x * x).sum() + 0.01
        b += g / h
    return b
def wf_offset(D, base, feat, min_dates=5):
    ds = sorted(D['dt'].unique()); out = []
    for i, d in enumerate(ds):
        if i < min_dates: continue
        tr = D[D['dt'] < d]; te = D[D['dt'] == d]
        if len(tr) < 50 or len(te) == 0: continue
        b = fitb(tr['hit'].values, lg_(tr[base].values), tr[feat].values)
        p1 = 1 / (1 + np.exp(-(lg_(te[base].values) + b * te[feat].values)))
        out.append(pd.DataFrame({'dt': d, 'y': te['hit'].values, 'p0': np.clip(te[base].values, 0.005, 0.995), 'p1': p1, 'b': b}))
    if not out: return None
    O = pd.concat(out); dd = (O['p1'] - O['y']) ** 2 - (O['p0'] - O['y']) ** 2
    cl = dd.groupby(O['dt']).sum().values; C = len(cl)
    return {'n': int(len(O)), 'dates': C, 'brier_base': round(float(((O['p0'] - O['y']) ** 2).mean()), 5), 'brier_new': round(float(((O['p1'] - O['y']) ** 2).mean()), 5),
            'diff': round(float(dd.mean()), 5), 'se_date': round(math.sqrt(C / (C - 1.0) * (cl ** 2).sum()) / len(O), 5), 'days_better': int((cl < 0).sum()), 'beta_last': round(float(O['b'].iloc[-1]), 3)}
def terc(D, feat):
    if len(D) < 30: return []
    q = D[feat].quantile([1 / 3.0, 2 / 3.0]).values
    lab = np.where(D[feat] <= q[0], 'low(against)', np.where(D[feat] <= q[1], 'mid', 'high(for)'))
    o = []
    for l in ['low(against)', 'mid', 'high(for)']:
        x = D[lab == l]
        o.append({'t': l, 'n': int(len(x)), 'hit': round(float(x['hit'].mean()), 4), 'ask': round(float(x['ask'].mean()), 4), 'mid': round(float(x['mid'].mean()), 4), 'cp': round(float(x['cp'].mean()), 4), 'feat': round(float(x[feat].mean()), 3)})
    return o
res['legs'] = {}
segs = {'all': P, 'ask90': P[P['ask'] >= 0.90], 'yes_floor90': P[(P['ask'] >= 0.90) & (P['side'] == 'yes')], 'no_ceiling90': P[(P['ask'] >= 0.90) & (P['side'] == 'no')]}
for sn, D in segs.items():
    for feat in ['s_prod', 's_inc']:
        key = sn + '|' + feat
        res['legs'][key] = {'n': int(len(D)), 'hit': round(float(D['hit'].mean()), 4), 'ask': round(float(D['ask'].mean()), 4), 'mid': round(float(D['mid'].mean()), 4), 'cp': round(float(D['cp'].mean()), 4),
                            'terciles': terc(D, feat), 'wf_mid': wf_offset(D, 'mid', feat), 'wf_ask': wf_offset(D, 'ask', feat), 'wf_cp': wf_offset(D, 'cp', feat)}
        print(key, json.dumps(res['legs'][key]))
for mk in MK:
    D = P[(P['ask'] >= 0.90) & (P['market'] == mk)]
    key = 'ask90|' + mk + '|s_prod'
    res['legs'][key] = {'n': int(len(D)), 'terciles': terc(D, 's_prod'), 'wf_mid': wf_offset(D, 'mid', 's_prod') if len(D) > 200 else None}
    print(key, json.dumps(res['legs'][key]))
json.dump(res, open(OUT + 'res_t1_halflife.json', 'w'), indent=1, default=str)
