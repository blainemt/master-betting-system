#!/usr/bin/env python3
"""CLA-190 test 4c (NBA): the part of the team-total gap that comes from over-allocated minutes.
c = 240 / (sum of projected minutes of listed, not-Out players). Player level on four stats, then real Kalshi legs."""
import json, re, math
import numpy as np, pandas as pd
R = '/workspace/master-betting/research/claude_architect/reports/'
OUT = R + 'CLA-190_scripts/'
def nk(s): return re.sub('[^a-z]', '', s.lower())
games = {}
for l in open(R + 'CLA-058_scripts/box_full.jsonl'):
    j = json.loads(l); games[j['id']] = j
TG = pd.DataFrame([json.loads(l) for l in open(OUT + 'nba_team_anchor.jsonl')])
TG['c'] = 240.0 / TG['pm']
cd = dict(((r['e'], r['tm']), r['c']) for _, r in TG.iterrows())
print('team-games', len(TG), 'c mean/sd', round(float(TG['c'].mean()), 4), round(float(TG['c'].std()), 4), 'p10/p90', round(float(TG['c'].quantile(0.1)), 3), round(float(TG['c'].quantile(0.9)), 3))
res = {'c_mean': round(float(TG['c'].mean()), 4), 'c_sd': round(float(TG['c'].std()), 4)}
MKS = {'player_points': 'pts', 'player_rebounds': 'reb', 'player_assists': 'ast'}
rows = []
for l in open(R + 'CLA-053_scripts/fc_rows.jsonl'):
    j = json.loads(l)
    if j['e'] not in games: continue
    rec = {'e': j['e'], 'f': j['f'][:19], 'k': nk(j['k']), 'tm': j['tm'], 'st': j['st'], 'pm': j['pm']}
    for mk in MKS:
        v = j['m'].get(mk); rec[mk] = v[0] if v else np.nan
    rows.append(rec)
FC = pd.DataFrame(rows)
FC['ft'] = pd.to_datetime(FC['f'], utc=True); FC['tipt'] = pd.to_datetime(FC['e'].map(lambda e: games[e]['date']), utc=True)
FC = FC[FC['ft'] < FC['tipt']]; FC = FC[FC['ft'] == FC.groupby('e')['ft'].transform('max')].drop_duplicates(['e', 'k'])
act = FC[~FC['st'].str.contains('Out', case=False, na=False) & (FC['pm'] > 0)].copy()
box = {}
for gid, g in games.items():
    for p in g['players']:
        if p.get('min') and p['min'] > 0: box[(gid, nk(p['n']))] = p
act['c'] = [cd.get((e, t), np.nan) for e, t in zip(act['e'], act['tm'])]
act['bx'] = [box.get((e, k)) for e, k in zip(act['e'], act['k'])]
PL = act[act['bx'].notna() & act['c'].notna()].copy()
PL['d'] = PL['e'].map(lambda e: games[e]['date'][:10]); PL['min'] = PL['bx'].map(lambda b: b['min'])
for mk, s in MKS.items(): PL['y_' + s] = PL['bx'].map(lambda b: b[s])
def pdev(y, mu):
    mu = np.maximum(mu, 1e-6)
    return 2 * (np.where(y > 0, y * np.log(np.maximum(y, 1e-12) / mu), 0) - (y - mu))
# minutes first: does the budget factor fix projected minutes
G = [0.0, 0.25, 0.5, 0.75, 1.0]
res['minutes'] = {}
for g in G:
    m = PL['pm'].values * PL['c'].values ** g
    res['minutes'][str(g)] = {'mae': round(float(np.abs(m - PL['min'].values).mean()), 3), 'bias': round(float((m - PL['min'].values).mean()), 3)}
print('minutes (played rows %d)' % len(PL), json.dumps(res['minutes']))
res['player'] = {}
for mk, s in MKS.items():
    D = PL.dropna(subset=[mk]); base = pdev(D['y_' + s].values, D[mk].values)
    for g in G[1:]:
        dv = pdev(D['y_' + s].values, D[mk].values * D['c'].values ** g)
        dd = pd.Series(dv - base).groupby(D['d'].values).sum().values; C = len(dd)
        res['player']['%s|%.2f' % (s, g)] = {'n': int(len(D)), 'dev_prod': round(float(base.mean()), 4), 'diff': round(float((dv - base).mean()), 5), 'se_date': round(math.sqrt(C / (C - 1.0) * (dd ** 2).sum()) / len(D), 5), 'dates_better': int((dd < 0).sum()), 'dates': C}
    dsd = sorted(D['d'].unique()); a, b, ch = [], [], []
    for i, d in enumerate(dsd):
        if i < 5: continue
        tr = D[D['d'] < d]; te = D[D['d'] == d]
        gs = min(G, key=lambda g: pdev(tr['y_' + s].values, tr[mk].values * tr['c'].values ** g).mean())
        a.append(pdev(te['y_' + s].values, te[mk].values * te['c'].values ** gs)); b.append(pdev(te['y_' + s].values, te[mk].values)); ch.append(gs)
    cl = np.array([(x - y).sum() for x, y in zip(a, b)]); C = len(cl); n = sum(len(x) for x in a)
    res['player'][s + '|wf'] = {'n': int(n), 'dev_prod': round(float(sum(x.sum() for x in b) / n), 4), 'diff': round(float(cl.sum() / n), 5), 'se_date': round(math.sqrt(C / (C - 1.0) * (cl ** 2).sum()) / n, 5), 'dates_better': int((cl < 0).sum()), 'dates': C, 'gamma_chosen': pd.Series(ch).value_counts().to_dict()}
    print(s, json.dumps(dict((k, v) for k, v in res['player'].items() if k.startswith(s))))
q = PL['c'].quantile([1 / 3.0, 2 / 3.0]).values; tb = []
for lab, x in [('crowded rotation (c low)', PL[PL['c'] <= q[0]]), ('middle', PL[(PL['c'] > q[0]) & (PL['c'] <= q[1])]), ('thin rotation (c high)', PL[PL['c'] > q[1]])]:
    tb.append({'bucket': lab, 'n': int(len(x)), 'c': round(float(x['c'].mean()), 3), 'proj_min': round(float(x['pm'].mean()), 2), 'actual_min': round(float(x['min'].mean()), 2),
               'pts_actual_over_proj': round(float(x['y_pts'].sum() / x['player_points'].sum()), 3), 'reb_actual_over_proj': round(float(x['y_reb'].sum() / x['player_rebounds'].sum()), 3), 'ast_actual_over_proj': round(float(x['y_ast'].sum() / x['player_assists'].sum()), 3)})
    print(json.dumps(tb[-1]))
res['terciles'] = tb
# ---------------- real Kalshi legs, four markets
P = pd.DataFrame([json.loads(l) for l in open(R + 'CLA-053_scripts/nba_panel_box.jsonl')])
P['c'] = [cd.get((g, t), np.nan) for g, t in zip(P['gid'], P['team'])]
print('legs', len(P), 'with budget factor', int(P['c'].notna().sum()))
P = P.dropna(subset=['c', 'mean', 'sd', 'ask', 'hit']).copy()
P['mid'] = np.where(P['bid'].notna(), (P['ask'] + P['bid']) / 2, P['ask'])
P['s'] = np.where(P['side'] == 'yes', 1.0, -1.0) * (P['c'] - 1.0) * P['mean'] / P['sd'].clip(lower=0.5)
def lg_(p):
    p = np.clip(p, 0.005, 0.995); return np.log(p / (1 - p))
def fitb(y, off, x):
    b = 0.0
    for _ in range(30):
        p = 1 / (1 + np.exp(-(off + b * x))); g = ((y - p) * x).sum() - 0.01 * b; h = (p * (1 - p) * x * x).sum() + 0.01
        b += g / h
    return b
def wf_offset(D, base, feat, min_dates=5):
    dsx = sorted(D['dt'].unique()); out = []
    for i, d in enumerate(dsx):
        if i < min_dates: continue
        tr = D[D['dt'] < d]; te = D[D['dt'] == d]
        if len(tr) < 50 or len(te) == 0: continue
        b = fitb(tr['hit'].values, lg_(tr[base].values), tr[feat].values)
        p1 = 1 / (1 + np.exp(-(lg_(te[base].values) + b * te[feat].values)))
        out.append(pd.DataFrame({'dt': d, 'y': te['hit'].values, 'p0': np.clip(te[base].values, 0.005, 0.995), 'p1': p1, 'b': b}))
    if not out: return None
    O = pd.concat(out); dd = (O['p1'] - O['y']) ** 2 - (O['p0'] - O['y']) ** 2
    cl = dd.groupby(O['dt']).sum().values; C = len(cl)
    return {'n': int(len(O)), 'dates': C, 'brier_base': round(float(((O['p0'] - O['y']) ** 2).mean()), 5), 'brier_new': round(float(((O['p1'] - O['y']) ** 2).mean()), 5), 'diff': round(float(dd.mean()), 5),
            'se_date': round(math.sqrt(C / (C - 1.0) * (cl ** 2).sum()) / len(O), 5), 'days_better': int((cl < 0).sum()), 'beta_last': round(float(O['b'].iloc[-1]), 3)}
def terc(D, feat):
    if len(D) < 30: return []
    q = D[feat].quantile([1 / 3.0, 2 / 3.0]).values
    lab = np.where(D[feat] <= q[0], 'low(against)', np.where(D[feat] <= q[1], 'mid', 'high(for)')); o = []
    for l in ['low(against)', 'mid', 'high(for)']:
        x = D[lab == l]
        dd = (x['hit'] - x['mid']).groupby(x['dt']).sum().values; C = len(dd)
        o.append({'t': l, 'n': int(len(x)), 'hit': round(float(x['hit'].mean()), 4), 'ask': round(float(x['ask'].mean()), 4), 'mid': round(float(x['mid'].mean()), 4), 'cp': round(float(x['cp'].mean()), 4), 'feat': round(float(x[feat].mean()), 3),
                  'hit_minus_mid': round(float((x['hit'] - x['mid']).mean()), 4), 'se_date': round(math.sqrt(C / (C - 1.0) * (dd ** 2).sum()) / len(x), 4) if C > 1 else None})
    return o
res['legs'] = {}
for sn, D in {'all': P, 'ask90': P[P['ask'] >= 0.90], 'yes_floor90': P[(P['ask'] >= 0.90) & (P['side'] == 'yes')], 'no_ceiling90': P[(P['ask'] >= 0.90) & (P['side'] == 'no')],
              'yes_floor80': P[(P['ask'] >= 0.80) & (P['side'] == 'yes')], 'no_ceiling80': P[(P['ask'] >= 0.80) & (P['side'] == 'no')]}.items():
    res['legs'][sn] = {'n': int(len(D)), 'dates': int(D['dt'].nunique()), 'hit': round(float(D['hit'].mean()), 4), 'ask': round(float(D['ask'].mean()), 4), 'mid': round(float(D['mid'].mean()), 4), 'cp': round(float(D['cp'].mean()), 4),
                       'terciles': terc(D, 's'), 'wf_mid': wf_offset(D, 'mid', 's'), 'wf_ask': wf_offset(D, 'ask', 's'), 'wf_cp': wf_offset(D, 'cp', 's')}
    print(sn, json.dumps(res['legs'][sn]))
json.dump(res, open(OUT + 'res_t4c_minutes_budget.json', 'w'), indent=1, default=str)
