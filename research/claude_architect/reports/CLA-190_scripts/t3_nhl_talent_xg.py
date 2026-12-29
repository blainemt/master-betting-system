#!/usr/bin/env python3
"""CLA-190 test 3 (NHL): shooting-talent-adjusted expected goals, walk-forward.
Sources: research/nhl/cos050_cos051_2026-12-22/phys/pbp/*.json (600 games 2026-27), CLA-157 mp_all.jsonl (MoneyPuck
prior seasons, shots and goals only), CLA-120 gf26.jsonl (game totals), CLA-157 kl157.jsonl (real Kalshi points legs)."""
import json, glob, re, math, bisect
import numpy as np, pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
B = '/workspace/master-betting/'
R = B + 'research/claude_architect/reports/'
OUT = R + 'CLA-190_scripts/'
def nk(s): return re.sub('[^a-z]', '', s.lower())
def tsec(s):
    a, b = s.split(':'); return int(a) * 60 + int(b)
shots, rost, ginfo = [], [], {}
for f in sorted(glob.glob(B + 'research/nhl/cos050_cos051_2026-12-22/phys/pbp/*.json')):
    j = json.load(open(f)); gid = j['id']; d = j['gameDate']
    hid = j['homeTeam']['id']; aid = j['awayTeam']['id']
    ginfo[gid] = {'d': d, 'h': j['homeTeam']['abbrev'], 'a': j['awayTeam']['abbrev'], 'hid': hid, 'aid': aid}
    for r in j.get('rosterSpots', []):
        rost.append((gid, d, r['playerId'], r['teamId'], r.get('positionCode'), r['firstName']['default'] + ' ' + r['lastName']['default']))
    last = {}
    for p in j['plays']:
        t = p['typeDescKey']
        if t not in ('shot-on-goal', 'missed-shot', 'goal'): continue
        pd_ = p.get('periodDescriptor', {})
        if pd_.get('periodType') == 'SO': continue
        dt = p.get('details', {}); tm = dt.get('eventOwnerTeamId'); sc = p.get('situationCode', '1551')
        if tm is None or len(sc) != 4: continue
        home = tm == hid
        own = int(sc[2]) if home else int(sc[1]); opp = int(sc[1]) if home else int(sc[2]); og = int(sc[0]) if home else int(sc[3])
        sh = dt.get('scoringPlayerId') if t == 'goal' else dt.get('shootingPlayerId')
        x = dt.get('xCoord'); y = dt.get('yCoord')
        per = pd_.get('number', 1); ts = tsec(p.get('timeInPeriod', '00:00'))
        key = (tm, per)
        reb = 1 if (key in last and 0 <= ts - last[key] <= 3) else 0
        last[key] = ts
        if sh is None or x is None or y is None: continue
        en = 1 if (og == 0 or dt.get('goalieInNetId') is None) else 0
        ps = 1 if (own <= 1 and opp <= 1) else 0
        shots.append((gid, d, tm, sh, x, y, dt.get('zoneCode', 'O'), dt.get('shotType') or 'other', own, opp, en, ps, reb, 1 if t == 'goal' else 0))
S = pd.DataFrame(shots, columns=['gid', 'd', 'tm', 'sh', 'x', 'y', 'zone', 'type', 'own', 'opp', 'en', 'ps', 'reb', 'goal'])
RO = pd.DataFrame(rost, columns=['gid', 'd', 'pid', 'tm', 'pos', 'name'])
RO = RO[RO['pos'] != 'G'].copy(); RO['F'] = (RO['pos'] != 'D').astype(int)
print('games', len(ginfo), 'unblocked shots', len(S), 'goals', int(S['goal'].sum()), 'empty-net shots', int(S['en'].sum()), 'dates', S['d'].min(), S['d'].max(), 'skater-games', len(RO))
ax = S['x'].abs()
S['dist'] = np.where(S['zone'] == 'O', np.hypot(89 - ax, S['y']), np.where(S['zone'] == 'D', np.hypot(89 + ax, S['y']), np.hypot(89.0, S['y'])))
S['ang'] = np.where(S['zone'] == 'O', np.degrees(np.arctan2(S['y'].abs(), np.maximum(89 - ax, 0.5))), 0.0)
S['oz'] = (S['zone'] == 'O').astype(int); S['pp'] = (S['own'] > S['opp']).astype(int); S['shh'] = (S['own'] < S['opp']).astype(int)
TY = ['wrist', 'snap', 'slap', 'backhand', 'tip-in', 'deflected', 'wrap-around']
for t in TY: S['t_' + t] = (S['type'] == t).astype(int)
S['ld'] = np.log(S['dist'] + 1); S['ang2'] = S['ang'] ** 2 / 100.0
FE = ['dist', 'ld', 'ang', 'ang2', 'oz', 'pp', 'shh', 'reb'] + ['t_' + t for t in TY]
M = S[(S['en'] == 0) & (S['ps'] == 0)].copy().reset_index(drop=True)
dates = sorted(M['d'].unique()); d0 = pd.Timestamp(dates[0])
M['day'] = (pd.to_datetime(M['d']) - d0).dt.days
BURN = 21; STEP = 14
M['fold'] = np.where(M['day'] < BURN, 0, 1 + (M['day'] - BURN) // STEP)
M['xg'] = np.nan
for fo in sorted(M['fold'].unique()):
    tr = M[M['fold'] < fo] if fo > 0 else M[M['fold'] == 0]
    te = M['fold'] == fo
    sc = StandardScaler().fit(tr[FE].values)
    lr = LogisticRegression(C=1.0, max_iter=2000).fit(sc.transform(tr[FE].values), tr['goal'].values)
    M.loc[te, 'xg'] = lr.predict_proba(sc.transform(M.loc[te, FE].values))[:, 1]
T = M[M['fold'] > 0]
print('model shots', len(M), 'test shots', len(T), 'goals', int(T['goal'].sum()), 'sum xg', round(float(T['xg'].sum()), 1), 'base rate', round(float(T['goal'].mean()), 4))
def ll(y, p):
    p = np.clip(p, 1e-4, 0.97); return -(y * np.log(p) + (1 - y) * np.log(1 - p))
print('shot logloss: base rate', round(float(ll(T['goal'].values, np.full(len(T), M[M['fold'] == 0]['goal'].mean())).mean()), 5), 'xg', round(float(ll(T['goal'].values, T['xg'].values).mean()), 5))
# ---------------- prior-season finishing (MoneyPuck 2023-2025 only; the 2026 file is a late snapshot and is not used)
MP = pd.DataFrame([json.loads(l) for l in open(R + 'CLA-157_scripts/mp_all.jsonl')])
MP = MP[(MP['sit'] == 'all') & (MP['se'] <= 2025)].copy()
MP['F'] = (MP['pos'] != 'D').astype(int)
rpos = (MP.groupby('F')['g'].sum() / MP.groupby('F')['s'].sum()).to_dict()
W = {2025: 1.0, 2024: 0.7, 2023: 0.5}
MP['w'] = MP['se'].map(W)
MP['Gp'] = MP['g'] * MP['w']; MP['Ep'] = MP['s'] * MP['w'] * MP['F'].map(rpos); MP['GPp'] = MP['gp'] * MP['w']
PR = MP.groupby('p').agg(Gp=('Gp', 'sum'), Ep=('Ep', 'sum'), GPp=('GPp', 'sum')).to_dict('index')
print('prior shooting pct by position (F=1, D=0)', dict((k, round(v, 4)) for k, v in rpos.items()), 'players with a prior', len(PR))
# ---------------- as-of talent multipliers
KS = [10.0, 20.0, 40.0]
cg, cx = {}, {}
hist = {}
for k in KS: M['mult_%d' % k] = 1.0
M['mult_prior_only'] = 1.0; M['mult_cur_only'] = 1.0
idx_by_date = M.groupby('d').indices
for d in dates:
    ii = idx_by_date[d]; sh = M['sh'].values[ii]
    for k in KS:
        M.loc[M.index[ii], 'mult_%d' % k] = [(PR.get(s, {}).get('Gp', 0.0) + cg.get(s, 0.0) + k) / (PR.get(s, {}).get('Ep', 0.0) + cx.get(s, 0.0) + k) for s in sh]
    M.loc[M.index[ii], 'mult_prior_only'] = [(PR.get(s, {}).get('Gp', 0.0) + 20.0) / (PR.get(s, {}).get('Ep', 0.0) + 20.0) for s in sh]
    M.loc[M.index[ii], 'mult_cur_only'] = [(cg.get(s, 0.0) + 20.0) / (cx.get(s, 0.0) + 20.0) for s in sh]
    g_ = M['goal'].values[ii]; x_ = M['xg'].values[ii]
    for s, a, b in zip(sh, g_, x_):
        cg[s] = cg.get(s, 0.0) + a; cx[s] = cx.get(s, 0.0) + b
    for s in set(sh): hist.setdefault(s, []).append((d, cg[s], cx[s]))
def mult_asof(pid, d, k=20.0):
    h = hist.get(pid, []); i = bisect.bisect_left([t[0] for t in h], d)
    g, x = (h[i - 1][1], h[i - 1][2]) if i > 0 else (0.0, 0.0)
    p = PR.get(pid, {})
    return (p.get('Gp', 0.0) + g + k) / (p.get('Ep', 0.0) + x + k)
T = M[M['fold'] > 0].copy()
res = {'games': len(ginfo), 'shots_model': int(len(M)), 'shots_test': int(len(T)), 'test_goals': int(T['goal'].sum())}
res['shot_level'] = {}
base = ll(T['goal'].values, T['xg'].values)
for col in ['mult_10', 'mult_20', 'mult_40', 'mult_prior_only', 'mult_cur_only']:
    adj = ll(T['goal'].values, T['xg'].values * T[col].values)
    dd = pd.Series(adj - base).groupby(T['d'].values).sum().values; C = len(dd)
    res['shot_level'][col] = {'ll_xg': round(float(base.mean()), 5), 'll_adj': round(float(adj.mean()), 5), 'diff': round(float((adj - base).mean()), 6), 'se_date': round(math.sqrt(C / (C - 1.0) * (dd ** 2).sum()) / len(T), 6),
                              'dates_better': int((dd < 0).sum()), 'dates': C, 'mult_sd': round(float(T[col].std()), 4)}
    print('shot', col, json.dumps(res['shot_level'][col]))
q = T['mult_20'].quantile([0.2, 0.4, 0.6, 0.8]).values
T['mq'] = np.searchsorted(q, T['mult_20'].values)
tb = []
for b in range(5):
    x = T[T['mq'] == b]
    tb.append({'talent_quintile': b + 1, 'shots': int(len(x)), 'mult_mean': round(float(x['mult_20'].mean()), 3), 'goals': int(x['goal'].sum()), 'xg': round(float(x['xg'].sum()), 1), 'goals_over_xg': round(float(x['goal'].sum() / x['xg'].sum()), 3)})
    print(json.dumps(tb[-1]))
res['shot_quintiles'] = tb
# ---------------- player-game anytime goal (all dressed skaters)
ALL = S[S['ps'] == 0]
pg_goals = ALL.groupby(['gid', 'sh'])['goal'].sum().to_dict()
pg_xg = M.groupby(['gid', 'sh'])['xg'].sum().to_dict()
RO = RO.sort_values(['d', 'gid']).reset_index(drop=True)
gp, cxp, cgp = {}, {}, {}
lg = {0: [0.0, 0.0, 0.0], 1: [0.0, 0.0, 0.0]}   # by F flag: games, xg, goals
rows = []
day = (pd.to_datetime(RO['d']) - d0).dt.days.values
for d, grp in RO.groupby('d', sort=True):
    upd = []
    for gid, pid, Fp in zip(grp['gid'].values, grp['pid'].values, grp['F'].values):
        n = gp.get(pid, 0); L = lg[Fp]
        lx = L[1] / L[0] if L[0] > 0 else 0.1; lgl = L[2] / L[0] if L[0] > 0 else 0.1
        y = pg_goals.get((gid, pid), 0); xg_ = pg_xg.get((gid, pid), 0.0)
        p = PR.get(pid, {})
        lam0 = (cxp.get(pid, 0.0) + 5 * lx) / (n + 5.0)
        m = mult_asof(pid, d)
        lamg = (cgp.get(pid, 0.0) + 5 * lgl) / (n + 5.0)
        lamg2 = (p.get('Gp', 0.0) * 0.5 + cgp.get(pid, 0.0) + 5 * lgl) / (p.get('GPp', 0.0) * 0.5 + n + 5.0)
        rows.append((d, gid, pid, Fp, n, lam0, lam0 * m, lamg, lamg2, m, 1 if y > 0 else 0))
        upd.append((pid, Fp, y, xg_))
    for pid, Fp, y, xg_ in upd:
        gp[pid] = gp.get(pid, 0) + 1; cxp[pid] = cxp.get(pid, 0.0) + xg_; cgp[pid] = cgp.get(pid, 0.0) + y
        lg[Fp][0] += 1; lg[Fp][1] += xg_; lg[Fp][2] += y
PG = pd.DataFrame(rows, columns=['d', 'gid', 'pid', 'F', 'n', 'lam0', 'lam1', 'lamg', 'lamg2', 'mult', 'y'])
PG['day'] = (pd.to_datetime(PG['d']) - d0).dt.days
EV = PG[(PG['n'] >= 10) & (PG['day'] >= BURN)].copy()
# scale each rate so its mean equals the as-of observed scoring rate is NOT done; raw Poisson P(goal>=1)
res['player_goal'] = {'n': int(len(EV)), 'rate': round(float(EV['y'].mean()), 4)}
for c in ['lam0', 'lam1', 'lamg', 'lamg2']:
    p = 1 - np.exp(-EV[c].values)
    res['player_goal'][c] = {'mean_p': round(float(p.mean()), 4), 'brier': round(float(((p - EV['y']) ** 2).mean()), 5), 'logloss': round(float(ll(EV['y'].values, p).mean()), 5)}
p0 = 1 - np.exp(-EV['lam0'].values); p1 = 1 - np.exp(-EV['lam1'].values)
dd = pd.Series((p1 - EV['y'].values) ** 2 - (p0 - EV['y'].values) ** 2).groupby(EV['d'].values).sum().values; C = len(dd)
res['player_goal']['brier_diff_adj_minus_plain'] = round(float(((p1 - EV['y'].values) ** 2 - (p0 - EV['y'].values) ** 2).mean()), 6)
res['player_goal']['se_date'] = round(math.sqrt(C / (C - 1.0) * (dd ** 2).sum()) / len(EV), 6); res['player_goal']['dates_better'] = int((dd < 0).sum()); res['player_goal']['dates'] = C
print('player goal', json.dumps(res['player_goal']))
EV['p0'] = p0; EV['p1'] = p1
tb = []
for lab, c in [('plain xG', 'p0'), ('talent-adjusted xG', 'p1')]:
    for name, x in [('NO goal 95%+', EV[EV[c] <= 0.05]), ('NO goal 90-95%', EV[(EV[c] > 0.05) & (EV[c] <= 0.10)]), ('NO goal 85-90%', EV[(EV[c] > 0.10) & (EV[c] <= 0.15)]), ('YES goal 30%+', EV[EV[c] >= 0.30])]:
        if len(x): tb.append({'model': lab, 'bucket': name, 'n': int(len(x)), 'pred_no_goal': round(float(1 - x[c].mean()), 4), 'actual_no_goal': round(float(1 - x['y'].mean()), 4)})
        print(json.dumps(tb[-1]))
res['player_goal_buckets'] = tb
# where the two models disagree most
EV['dlt'] = EV['p1'] - EV['p0']
qq = EV['dlt'].quantile([0.1, 0.9]).values
tb = []
for lab, x in [('talent cuts P(goal) most (bottom 10%)', EV[EV['dlt'] <= qq[0]]), ('middle 80%', EV[(EV['dlt'] > qq[0]) & (EV['dlt'] < qq[1])]), ('talent raises P(goal) most (top 10%)', EV[EV['dlt'] >= qq[1]])]:
    tb.append({'bucket': lab, 'n': int(len(x)), 'plain': round(float(x['p0'].mean()), 4), 'adjusted': round(float(x['p1'].mean()), 4), 'actual': round(float(x['y'].mean()), 4)})
    print(json.dumps(tb[-1]))
res['player_goal_disagree'] = tb
# ---------------- real Kalshi points legs
names = {}
for gid, pid, tm, nm in zip(RO['gid'].values, RO['pid'].values, RO['tm'].values, RO['name'].values):
    gi = ginfo[gid]; ab = gi['h'] if tm == gi['hid'] else gi['a']
    names[(nk(nm), ab)] = pid
KL = pd.DataFrame([json.loads(l) for l in open(R + 'CLA-157_scripts/kl157.jsonl')])
KL['pid'] = [names.get((nk(a), b)) for a, b in zip(KL['pl'], KL['tm'])]
print('kalshi legs', len(KL), 'matched', int(KL['pid'].notna().sum()), 'dates', KL['d'].min(), KL['d'].max(), KL['d'].nunique(), 'sides', KL['sd'].value_counts().to_dict())
KL = KL.dropna(subset=['pid', 'ask', 'w']).copy()
KL['mult'] = [mult_asof(int(p), d) for p, d in zip(KL['pid'], KL['d'])]
KL['mid'] = np.where(KL['bid'].notna(), (KL['ask'] + KL['bid']) / 2, KL['ask'])
KL['s'] = np.where(KL['sd'] == 'yes', 1.0, -1.0) * np.log(KL['mult'])
KL['hit'] = KL['w'].astype(int); KL['dt'] = KL['d']
def lg_(p):
    p = np.clip(p, 0.005, 0.995); return np.log(p / (1 - p))
def fitb(y, off, x):
    b = 0.0
    for _ in range(30):
        p = 1 / (1 + np.exp(-(off + b * x))); g = ((y - p) * x).sum() - 0.01 * b; h = (p * (1 - p) * x * x).sum() + 0.01
        b += g / h
    return b
def wf_offset(D, base, feat, min_dates=4):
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
res['kalshi_points'] = {}
for sn, D in {'all': KL, 'ask90': KL[KL['ask'] >= 0.90], 'no_ceiling90': KL[(KL['ask'] >= 0.90) & (KL['sd'] == 'no')], 'yes_floor80': KL[(KL['ask'] >= 0.80) & (KL['sd'] == 'yes')]}.items():
    if len(D) < 30: continue
    res['kalshi_points'][sn] = {'n': int(len(D)), 'hit': round(float(D['hit'].mean()), 4), 'ask': round(float(D['ask'].mean()), 4), 'mid': round(float(D['mid'].mean()), 4), 'cp': round(float(D['cp'].mean()), 4),
                                'terciles': terc(D, 's'), 'wf_mid': wf_offset(D, 'mid', 's'), 'wf_ask': wf_offset(D, 'ask', 's'), 'wf_cp': wf_offset(D, 'cp', 's')}
    print('kalshi', sn, json.dumps(res['kalshi_points'][sn]))
# ---------------- tail totals: team finishing-talent tilt
M['xga'] = M['xg'] * M['mult_20']
tg = M.groupby(['gid', 'tm']).agg(x=('xg', 'sum'), xa=('xga', 'sum')).reset_index()
tot = {}
for l in open(R + 'CLA-120_scripts/gf26.jsonl'):
    j = json.loads(l)
    if j.get('tot') is not None and 'gid' in j: tot[j['gid']] = j['tot']
st = {}
grow = []
for gid in sorted(ginfo, key=lambda g: (ginfo[g]['d'], g)):
    gi = ginfo[gid]; a = tg[tg['gid'] == gid]
    if len(a) != 2 or gid not in tot: continue
    h = st.get(gi['hid'], [0, 0.0, 0.0, 0.0]); aw = st.get(gi['aid'], [0, 0.0, 0.0, 0.0])
    if h[0] >= 10 and aw[0] >= 10:
        plain = (h[1] + h[3]) / h[0] + (aw[1] + aw[3]) / aw[0]
        adj = (h[2] + h[3]) / h[0] + (aw[2] + aw[3]) / aw[0]
        grow.append({'gid': gid, 'd': gi['d'], 'plain': plain / 2, 'adj': adj / 2, 'tilt': (adj - plain) / 2, 'tot': tot[gid]})
    for tm_, opp_ in [(gi['hid'], gi['aid']), (gi['aid'], gi['hid'])]:
        me = a[a['tm'] == tm_]; op = a[a['tm'] == opp_]
        s_ = st.setdefault(tm_, [0, 0.0, 0.0, 0.0])
        s_[0] += 1; s_[1] += float(me['x'].sum()); s_[2] += float(me['xa'].sum()); s_[3] += float(op['x'].sum())
GM = pd.DataFrame(grow)
print('games with both teams at 10+ games', len(GM), 'tilt sd', round(float(GM['tilt'].std()), 4), 'plain sd', round(float(GM['plain'].std()), 4), 'total sd', round(float(GM['tot'].std()), 3))
res['tail'] = {'games': int(len(GM)), 'tilt_sd': round(float(GM['tilt'].std()), 4), 'plain_sd': round(float(GM['plain'].std()), 4)}
GM['day'] = (pd.to_datetime(GM['d']) - d0).dt.days; GM['fold'] = GM['day'] // 14
fl = sorted(GM['fold'].unique())
def wf_tail(thr, feats):
    out = []
    for fo in fl[2:]:
        tr = GM[GM['fold'] < fo]; te = GM[GM['fold'] == fo]
        if len(tr) < 80 or len(te) == 0: continue
        ytr = (tr['tot'] >= thr).astype(int).values; p0 = (ytr.sum() + 1.0) / (len(ytr) + 2.0)
        mu = tr[feats].mean(); sdv = tr[feats].std() + 1e-9
        lr = LogisticRegression(C=0.3, max_iter=500).fit(((tr[feats] - mu) / sdv).values, ytr)
        out.append(pd.DataFrame({'d': te['d'].values, 'y': (te['tot'] >= thr).astype(int).values, 'p0': p0, 'p1': lr.predict_proba(((te[feats] - mu) / sdv).values)[:, 1]}))
    O = pd.concat(out); dd = (O['p1'] - O['y']) ** 2 - (O['p0'] - O['y']) ** 2
    cl = dd.groupby(O['d']).sum().values; C = len(cl)
    return {'n': int(len(O)), 'rate': round(float(O['y'].mean()), 4), 'brier_base': round(float(((O['p0'] - O['y']) ** 2).mean()), 5), 'brier_feat': round(float(((O['p1'] - O['y']) ** 2).mean()), 5), 'diff': round(float(dd.mean()), 5), 'se_date': round(math.sqrt(C / (C - 1.0) * (cl ** 2).sum()) / len(O), 5)}
for thr in [7, 8, 9, 10]:
    for nm, fs in [('plain', ['plain']), ('adj', ['adj']), ('plain+tilt', ['plain', 'tilt'])]:
        res['tail']['over_%d|%s' % (thr, nm)] = wf_tail(thr, fs)
        print('tot>=%d' % thr, nm, json.dumps(res['tail']['over_%d|%s' % (thr, nm)]))
q = GM['tilt'].quantile([1 / 3.0, 2 / 3.0]).values
tb = []
for lab, x in [('low finishing talent', GM[GM['tilt'] <= q[0]]), ('middle', GM[(GM['tilt'] > q[0]) & (GM['tilt'] <= q[1])]), ('high finishing talent', GM[GM['tilt'] > q[1]])]:
    tb.append({'bucket': lab, 'n': int(len(x)), 'tilt': round(float(x['tilt'].mean()), 3), 'mean_tot': round(float(x['tot'].mean()), 3), 'no_over_7.5': round(float((x['tot'] <= 7).mean()), 4), 'no_over_8.5': round(float((x['tot'] <= 8).mean()), 4), 'no_over_9.5': round(float((x['tot'] <= 9).mean()), 4), 'over_3.5': round(float((x['tot'] >= 4).mean()), 4)})
    print(json.dumps(tb[-1]))
res['tail_terciles'] = tb
json.dump(res, open(OUT + 'res_t3_talent_xg.json', 'w'), indent=1, default=str)
