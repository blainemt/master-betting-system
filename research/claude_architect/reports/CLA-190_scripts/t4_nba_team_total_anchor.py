#!/usr/bin/env python3
"""CLA-190 test 4 (NBA): anchor the sum of production player point projections to the market team total.
Sources: CLA-053 fc_rows.jsonl (production forecast snapshots), CLA-058 box_full.jsonl, CLA-078 nba_2027_ou.jsonl,
CLA-053 nba_panel_box.jsonl (real Kalshi legs)."""
import json, re, math
import numpy as np, pandas as pd
R = '/workspace/master-betting/research/claude_architect/reports/'
OUT = R + 'CLA-190_scripts/'
def nk(s): return re.sub('[^a-z]', '', s.lower())
games = {}
for l in open(R + 'CLA-058_scripts/box_full.jsonl'):
    j = json.loads(l); games[j['id']] = j
ou = {}
for l in open(R + 'CLA-078_scripts/nba_2027_ou.jsonl'):
    j = json.loads(l); ou[j['id']] = j
# sign convention of the stored spread
hm, sp = [], []
for gid, g in games.items():
    o = ou.get(gid)
    if not o or o['sp'] is None: continue
    h = [t for t in g['teams'] if t['ha'] == 'home'][0]; a = [t for t in g['teams'] if t['ha'] == 'away'][0]
    hm.append(h['s'] - a['s']); sp.append(o['sp'])
c = float(np.corrcoef(hm, sp)[0, 1])
print('games with line', len(hm), 'corr(home margin, stored spread)', round(c, 3), '=> stored spread is', 'home line (negative = home favoured)' if c < 0 else 'away line')
sgn = -1.0 if c < 0 else 1.0
rows = []
for l in open(R + 'CLA-053_scripts/fc_rows.jsonl'):
    j = json.loads(l)
    pp = j['m'].get('player_points')
    if pp is None: continue
    rows.append((j['e'], j['f'][:19], j['k'], j['tm'], j['st'], j['pm'], pp[0], pp[1]))
FC = pd.DataFrame(rows, columns=['e', 'f', 'k', 'tm', 'st', 'pm', 'mu', 'sd'])
FC['ft'] = pd.to_datetime(FC['f'], utc=True)
FC['tip'] = FC['e'].map(lambda e: games[e]['date'] if e in games else None)
FC = FC[FC['tip'].notna()].copy()
FC['tipt'] = pd.to_datetime(FC['tip'], utc=True)
FC = FC[FC['ft'] < FC['tipt']]
last = FC.groupby('e')['ft'].transform('max')
S = FC[FC['ft'] == last].copy()
S['lead_min'] = (S['tipt'] - S['ft']).dt.total_seconds() / 60
S['k'] = S['k'].map(nk)
S = S.drop_duplicates(['e', 'k'])
print('events with a pre-tip snapshot', S['e'].nunique(), 'median lead minutes', round(float(S.groupby('e')['lead_min'].first().median()), 1), 'statuses', S['st'].value_counts().to_dict())
act = S[~S['st'].str.contains('Out', case=False, na=False) & (S['pm'] > 0)]
TT = act.groupby(['e', 'tm']).agg(S=('mu', 'sum'), n=('mu', 'size'), pm=('pm', 'sum')).reset_index()
recs = []
for _, r in TT.iterrows():
    g = games[r['e']]; o = ou.get(r['e'])
    if not o or o['ou'] is None or o['sp'] is None: continue
    t = [t for t in g['teams'] if t['a'] == r['tm']]
    if not t: continue
    t = t[0]
    edge = sgn * o['sp'] / 2.0 * (1 if t['ha'] == 'home' else -1)   # home expected margin / 2
    recs.append({'e': r['e'], 'tm': r['tm'], 'd': g['date'][:10], 'S': r['S'], 'n': r['n'], 'pm': r['pm'], 'T': o['ou'] / 2.0 + edge, 'act': t['s'], 'ha': t['ha']})
TG = pd.DataFrame(recs)
TG['k'] = TG['T'] / TG['S']
print('team-games', len(TG), 'dates', TG['d'].min(), TG['d'].max(), 'unmatched team rows', len(TT) - len(TG))
res = {'team_games': int(len(TG)), 'sum_proj_mean': round(float(TG['S'].mean()), 2), 'market_mean': round(float(TG['T'].mean()), 2), 'actual_mean': round(float(TG['act'].mean()), 2),
       'proj_minutes_mean': round(float(TG['pm'].mean()), 1),
       'k_mean': round(float(TG['k'].mean()), 4), 'k_sd': round(float(TG['k'].std()), 4), 'k_p10_p90': [round(float(TG['k'].quantile(0.1)), 3), round(float(TG['k'].quantile(0.9)), 3)],
       'mae_S': round(float((TG['S'] - TG['act']).abs().mean()), 2), 'mae_T': round(float((TG['T'] - TG['act']).abs().mean()), 2),
       'corr_S_act': round(float(np.corrcoef(TG['S'], TG['act'])[0, 1]), 3), 'corr_T_act': round(float(np.corrcoef(TG['T'], TG['act'])[0, 1]), 3), 'corr_S_T': round(float(np.corrcoef(TG['S'], TG['T'])[0, 1]), 3)}
# does k carry information about the actual total beyond S?  act/S regressed on k
x = np.log(TG['k'].values); y = np.log(TG['act'].values / TG['S'].values)
b = float(np.cov(x, y)[0, 1] / np.var(x, ddof=1)); res['slope_log_actual_over_S_on_log_k'] = round(b, 3)
print(json.dumps(res))
# ---------------- player level
box = {}
for gid, g in games.items():
    for p in g['players']:
        if p.get('min') and p['min'] > 0: box[(gid, nk(p['n']))] = p
kmap = dict(((r['e'], r['tm']), r['k']) for _, r in TG.iterrows())
pl = []
for _, r in act.iterrows():
    kk = kmap.get((r['e'], r['tm'])); bx = box.get((r['e'], r['k']))
    if kk is None or bx is None: continue
    pl.append({'e': r['e'], 'd': games[r['e']]['date'][:10], 'k': r['k'], 'mu': r['mu'], 'sd': r['sd'], 'kt': kk, 'y': bx['pts']})
PL = pd.DataFrame(pl)
def pdev(y, mu):
    mu = np.maximum(mu, 1e-6)
    return 2 * (np.where(y > 0, y * np.log(np.maximum(y, 1e-12) / mu), 0) - (y - mu))
res['player_rows'] = int(len(PL)); res['player_gamma'] = {}
base_dev = pdev(PL['y'].values, PL['mu'].values); base_ae = np.abs(PL['y'].values - PL['mu'].values)
for gam in [0.0, 0.25, 0.5, 0.75, 1.0]:
    m = PL['mu'].values * PL['kt'].values ** gam
    dv = pdev(PL['y'].values, m); ae = np.abs(PL['y'].values - m)
    dd = pd.Series(dv - base_dev).groupby(PL['d'].values).sum().values; C = len(dd)
    res['player_gamma'][str(gam)] = {'mae': round(float(ae.mean()), 4), 'dev': round(float(dv.mean()), 4), 'dev_diff': round(float((dv - base_dev).mean()), 5),
                                     'se_date': round(math.sqrt(C / (C - 1.0) * (dd ** 2).sum()) / len(PL), 5), 'dates_better': int((dd < 0).sum()), 'dates': C, 'bias': round(float((m - PL['y'].values).mean()), 3)}
    print('gamma', gam, json.dumps(res['player_gamma'][str(gam)]))
# walk-forward gamma: choose on earlier dates, apply to the next date
ds = sorted(PL['d'].unique()); G = [0.0, 0.25, 0.5, 0.75, 1.0]
wf_d, wf_b, wf_c = [], [], []
for i, d in enumerate(ds):
    if i < 5: continue
    tr = PL[PL['d'] < d]; te = PL[PL['d'] == d]
    gs = min(G, key=lambda g: pdev(tr['y'].values, tr['mu'].values * tr['kt'].values ** g).mean())
    wf_d.append(pdev(te['y'].values, te['mu'].values * te['kt'].values ** gs)); wf_b.append(pdev(te['y'].values, te['mu'].values)); wf_c.append((d, gs, len(te)))
a = np.concatenate(wf_d); b0 = np.concatenate(wf_b)
cl = np.array([(x - y).sum() for x, y in zip(wf_d, wf_b)]); C = len(cl)
res['player_wf_gamma'] = {'n': int(len(a)), 'dev_anchor': round(float(a.mean()), 4), 'dev_prod': round(float(b0.mean()), 4), 'diff': round(float((a - b0).mean()), 5), 'se_date': round(math.sqrt(C / (C - 1.0) * (cl ** 2).sum()) / len(a), 5),
                          'dates_better': int((cl < 0).sum()), 'dates': C, 'gamma_chosen': pd.Series([c[1] for c in wf_c]).value_counts().to_dict()}
print('WF gamma', json.dumps(res['player_wf_gamma']))
# ---------------- real Kalshi legs (points)
P = pd.DataFrame([json.loads(l) for l in open(R + 'CLA-053_scripts/nba_panel_box.jsonl')])
P = P[P['market'] == 'player_points'].copy()
P['kt'] = [kmap.get((g, t)) for g, t in zip(P['gid'], P['team'])]
print('points legs', len(P), 'with team anchor', int(P['kt'].notna().sum()))
P = P.dropna(subset=['kt', 'mean', 'sd', 'ask', 'hit']).copy()
P['mid'] = np.where(P['bid'].notna(), (P['ask'] + P['bid']) / 2, P['ask'])
sg = np.where(P['side'] == 'yes', 1.0, -1.0)
P['s_anchor'] = sg * (P['kt'] - 1.0) * P['mean'] / P['sd'].clip(lower=0.5)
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
segs = {'points_all': P, 'points_ask90': P[P['ask'] >= 0.90], 'points_yes_floor90': P[(P['ask'] >= 0.90) & (P['side'] == 'yes')], 'points_no_ceiling90': P[(P['ask'] >= 0.90) & (P['side'] == 'no')],
        'points_yes_floor80': P[(P['ask'] >= 0.80) & (P['side'] == 'yes')], 'points_no_ceiling80': P[(P['ask'] >= 0.80) & (P['side'] == 'no')]}
for sn, D in segs.items():
    res['legs'][sn] = {'n': int(len(D)), 'hit': round(float(D['hit'].mean()), 4), 'ask': round(float(D['ask'].mean()), 4), 'mid': round(float(D['mid'].mean()), 4), 'cp': round(float(D['cp'].mean()), 4),
                       'terciles': terc(D, 's_anchor'), 'wf_mid': wf_offset(D, 'mid', 's_anchor'), 'wf_ask': wf_offset(D, 'ask', 's_anchor'), 'wf_cp': wf_offset(D, 'cp', 's_anchor')}
    print(sn, json.dumps(res['legs'][sn]))
TG.to_json(OUT + 'nba_team_anchor.jsonl', orient='records', lines=True)
json.dump(res, open(OUT + 'res_t4_team_anchor.json', 'w'), indent=1, default=str)
