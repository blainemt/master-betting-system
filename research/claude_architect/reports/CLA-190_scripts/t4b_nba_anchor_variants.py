#!/usr/bin/env python3
"""CLA-190 test 4b (NBA): team-total anchoring with a minutes-normalised sum (k240) and an as-of relative factor (krel)."""
import json, re, math
import numpy as np, pandas as pd
R = '/workspace/master-betting/research/claude_architect/reports/'
OUT = R + 'CLA-190_scripts/'
def nk(s): return re.sub('[^a-z]', '', s.lower())
games = {}
for l in open(R + 'CLA-058_scripts/box_full.jsonl'):
    j = json.loads(l); games[j['id']] = j
TG = pd.DataFrame([json.loads(l) for l in open(OUT + 'nba_team_anchor.jsonl')])
TG['k240'] = TG['T'] / (TG['S'] * 240.0 / TG['pm'])
TG = TG.sort_values('d').reset_index(drop=True)
ds = sorted(TG['d'].unique()); med = {}
for d in ds:
    pr = TG[TG['d'] < d]
    med[d] = float(pr['k'].median()) if len(pr) >= 20 else np.nan
TG['krel'] = TG['k'] / TG['d'].map(med)
print('k240 mean/sd', round(float(TG['k240'].mean()), 4), round(float(TG['k240'].std()), 4), 'krel mean/sd', round(float(TG['krel'].mean()), 4), round(float(TG['krel'].std()), 4),
      'corr(k, pm)', round(float(np.corrcoef(TG['k'], TG['pm'])[0, 1]), 3), 'corr(k, n players)', round(float(np.corrcoef(TG['k'], TG['n'])[0, 1]), 3))
res = {'k240_mean': round(float(TG['k240'].mean()), 4), 'k240_sd': round(float(TG['k240'].std()), 4), 'krel_sd': round(float(TG['krel'].std()), 4),
       'corr_k_pm': round(float(np.corrcoef(TG['k'], TG['pm'])[0, 1]), 3), 'corr_k_n': round(float(np.corrcoef(TG['k'], TG['n'])[0, 1]), 3)}
# team level: which rescaled sum tracks the actual team score
TG['S240'] = TG['S'] * 240.0 / TG['pm']
res['team'] = {'mae_S': round(float((TG['S'] - TG['act']).abs().mean()), 2), 'mae_S240': round(float((TG['S240'] - TG['act']).abs().mean()), 2), 'mae_T': round(float((TG['T'] - TG['act']).abs().mean()), 2),
               'bias_S240': round(float((TG['S240'] - TG['act']).mean()), 2), 'corr_S240_act': round(float(np.corrcoef(TG['S240'], TG['act'])[0, 1]), 3), 'corr_T_act': round(float(np.corrcoef(TG['T'], TG['act'])[0, 1]), 3)}
print(json.dumps(res['team']))
kd = dict(((r['e'], r['tm']), (r['k'], r['k240'], r['krel'])) for _, r in TG.iterrows())
rows = []
for l in open(R + 'CLA-053_scripts/fc_rows.jsonl'):
    j = json.loads(l); pp = j['m'].get('player_points')
    if pp is None or j['e'] not in games: continue
    rows.append((j['e'], j['f'][:19], nk(j['k']), j['tm'], j['st'], j['pm'], pp[0], pp[1]))
FC = pd.DataFrame(rows, columns=['e', 'f', 'k', 'tm', 'st', 'pm', 'mu', 'sd'])
FC['ft'] = pd.to_datetime(FC['f'], utc=True); FC['tipt'] = pd.to_datetime(FC['e'].map(lambda e: games[e]['date']), utc=True)
FC = FC[FC['ft'] < FC['tipt']]; FC = FC[FC['ft'] == FC.groupby('e')['ft'].transform('max')].drop_duplicates(['e', 'k'])
act = FC[~FC['st'].str.contains('Out', case=False, na=False) & (FC['pm'] > 0)]
box = {}
for gid, g in games.items():
    for p in g['players']:
        if p.get('min') and p['min'] > 0: box[(gid, nk(p['n']))] = p
pl = []
for e, k, tm, pm, mu, sd in zip(act['e'], act['k'], act['tm'], act['pm'], act['mu'], act['sd']):
    kk = kd.get((e, tm)); bx = box.get((e, k))
    if kk is None: continue
    pl.append({'e': e, 'd': games[e]['date'][:10], 'k': k, 'pm': pm, 'mu': mu, 'sd': sd, 'kraw': kk[0], 'k240': kk[1], 'krel': kk[2], 'played': bx is not None, 'y': bx['pts'] if bx else np.nan, 'min': bx['min'] if bx else 0})
PL = pd.DataFrame(pl)
res['listed_active_rows'] = int(len(PL)); res['share_played'] = round(float(PL['played'].mean()), 4)
res['proj_minutes_of_non_players_share'] = round(float(PL[~PL['played']]['pm'].sum() / PL['pm'].sum()), 4)
print('active listed rows', len(PL), 'share who played', res['share_played'], 'share of projected minutes on players who did not play', res['proj_minutes_of_non_players_share'])
PL = PL[PL['played']].copy()
res['minutes_bias_played'] = round(float((PL['pm'] - PL['min']).mean()), 3)
def pdev(y, mu):
    mu = np.maximum(mu, 1e-6)
    return 2 * (np.where(y > 0, y * np.log(np.maximum(y, 1e-12) / mu), 0) - (y - mu))
G = [0.0, 0.25, 0.5, 0.75, 1.0]
res['player'] = {}
for col in ['kraw', 'k240', 'krel']:
    D = PL.dropna(subset=[col]); base = pdev(D['y'].values, D['mu'].values)
    for g in G[1:]:
        dv = pdev(D['y'].values, D['mu'].values * D[col].values ** g)
        dd = pd.Series(dv - base).groupby(D['d'].values).sum().values; C = len(dd)
        res['player']['%s|%.2f' % (col, g)] = {'n': int(len(D)), 'dev_prod': round(float(base.mean()), 4), 'dev': round(float(dv.mean()), 4), 'diff': round(float((dv - base).mean()), 5), 'se_date': round(math.sqrt(C / (C - 1.0) * (dd ** 2).sum()) / len(D), 5), 'dates_better': int((dd < 0).sum()), 'dates': C}
        print(col, g, json.dumps(res['player']['%s|%.2f' % (col, g)]))
    dsd = sorted(D['d'].unique()); a, b, ch = [], [], []
    for i, d in enumerate(dsd):
        if i < 5: continue
        tr = D[D['d'] < d]; te = D[D['d'] == d]
        gs = min(G, key=lambda g: pdev(tr['y'].values, tr['mu'].values * tr[col].values ** g).mean())
        a.append(pdev(te['y'].values, te['mu'].values * te[col].values ** gs)); b.append(pdev(te['y'].values, te['mu'].values)); ch.append(gs)
    cl = np.array([(x - y).sum() for x, y in zip(a, b)]); C = len(cl); n = sum(len(x) for x in a)
    res['player'][col + '|wf'] = {'n': int(n), 'diff': round(float(cl.sum() / n), 5), 'se_date': round(math.sqrt(C / (C - 1.0) * (cl ** 2).sum()) / n, 5), 'dates_better': int((cl < 0).sum()), 'dates': C, 'gamma_chosen': pd.Series(ch).value_counts().to_dict()}
    print(col, 'WF', json.dumps(res['player'][col + '|wf']))
# bucket table: players on teams the market marks down / up relative to the production sum
D = PL.dropna(subset=['k240']).copy(); q = D['k240'].quantile([1 / 3.0, 2 / 3.0]).values
tb = []
for lab, x in [('market below production sum (k240 low)', D[D['k240'] <= q[0]]), ('middle', D[(D['k240'] > q[0]) & (D['k240'] <= q[1])]), ('market above production sum (k240 high)', D[D['k240'] > q[1]])]:
    tb.append({'bucket': lab, 'n': int(len(x)), 'k240': round(float(x['k240'].mean()), 3), 'proj_pts': round(float(x['mu'].mean()), 2), 'actual_pts': round(float(x['y'].mean()), 2), 'actual_over_proj': round(float(x['y'].sum() / x['mu'].sum()), 3)})
    print(json.dumps(tb[-1]))
res['player_terciles_k240'] = tb
# ---------------- real Kalshi points legs
P = pd.DataFrame([json.loads(l) for l in open(R + 'CLA-053_scripts/nba_panel_box.jsonl')])
P = P[P['market'] == 'player_points'].copy()
P['k240'] = [kd.get((g, t), (np.nan, np.nan, np.nan))[1] for g, t in zip(P['gid'], P['team'])]
P = P.dropna(subset=['k240', 'mean', 'sd', 'ask', 'hit']).copy()
P['mid'] = np.where(P['bid'].notna(), (P['ask'] + P['bid']) / 2, P['ask'])
P['s'] = np.where(P['side'] == 'yes', 1.0, -1.0) * (P['k240'] - 1.0) * P['mean'] / P['sd'].clip(lower=0.5)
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
        o.append({'t': l, 'n': int(len(x)), 'hit': round(float(x['hit'].mean()), 4), 'ask': round(float(x['ask'].mean()), 4), 'mid': round(float(x['mid'].mean()), 4), 'cp': round(float(x['cp'].mean()), 4), 'feat': round(float(x[feat].mean()), 3)})
    return o
res['legs'] = {}
for sn, D in {'points_all': P, 'points_ask90': P[P['ask'] >= 0.90], 'points_yes_floor90': P[(P['ask'] >= 0.90) & (P['side'] == 'yes')], 'points_no_ceiling90': P[(P['ask'] >= 0.90) & (P['side'] == 'no')],
              'points_yes_floor80': P[(P['ask'] >= 0.80) & (P['side'] == 'yes')], 'points_no_ceiling80': P[(P['ask'] >= 0.80) & (P['side'] == 'no')]}.items():
    res['legs'][sn] = {'n': int(len(D)), 'hit': round(float(D['hit'].mean()), 4), 'ask': round(float(D['ask'].mean()), 4), 'mid': round(float(D['mid'].mean()), 4), 'cp': round(float(D['cp'].mean()), 4),
                       'terciles': terc(D, 's'), 'wf_mid': wf_offset(D, 'mid', 's'), 'wf_ask': wf_offset(D, 'ask', 's'), 'wf_cp': wf_offset(D, 'cp', 's')}
    print(sn, json.dumps(res['legs'][sn]))
json.dump(res, open(OUT + 'res_t4b_anchor_variants.json', 'w'), indent=1, default=str)
