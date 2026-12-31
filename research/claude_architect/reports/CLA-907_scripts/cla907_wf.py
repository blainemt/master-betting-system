#!/usr/bin/env python3
"""CLA-907 pass 4: walk-forward tests of the wide-open 3PA twin (NBA-04).
Reads JSON/JSONL only. No database. Results for games on/after 2026-12-27 are never read.
Run: python3 cla907_wf.py   (writes cla907_results.json beside this file)
"""
import json, glob, re, math, os, warnings
import numpy as np, pandas as pd
from datetime import datetime
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import HistGradientBoostingClassifier
warnings.filterwarnings('ignore')
R = '/workspace/master-betting/'
REP = R + 'research/claude_architect/reports/'
OUT = REP + 'CLA-907_scripts/'
SEAL = '2026-12-27'
rng = np.random.default_rng(907)
RES = {}
SUF = {'Jr.', 'Jr', 'Sr.', 'Sr', 'II', 'III', 'IV'}


def nc(s):
    w = [x for x in str(s).split(' ') if x not in SUF]
    return re.sub('[^A-Za-z]', '', w[0][:1] + w[-1]).upper()


def logit(p):
    p = np.clip(np.asarray(p, float), 1e-4, 1 - 1e-4)
    return np.log(p / (1 - p))


def pts(t):
    return datetime.fromisoformat(t.replace('Z', '+00:00'))


def cl_mean(d, g):
    d = np.asarray(d, float); N = len(d); m = d.mean()
    s = pd.DataFrame({'d': d, 'g': g}).groupby('g').d.agg(['sum', 'count'])
    G = len(s)
    if G < 2:
        return m, float('nan'), N, G
    e = s['sum'] - m * s['count']
    return m, math.sqrt((e ** 2).sum() * G / (G - 1)) / N, N, G


def contrast(r, z, g, cut=0.43):
    """high-minus-low tercile contrast of residual r, cluster-robust by g."""
    r = np.asarray(r, float); z = np.asarray(z, float)
    hi = z > cut; lo = z < -cut; nh = hi.sum(); nl = lo.sum()
    if nh < 8 or nl < 8:
        return None
    mh = r[hi].mean(); ml = r[lo].mean()
    u = np.where(hi, (r - mh) / nh, 0.0) - np.where(lo, (r - ml) / nl, 0.0)
    uc = pd.Series(u).groupby(np.asarray(g)).sum(); G = len(uc)
    se = math.sqrt((uc ** 2).sum() * G / (G - 1))
    return dict(nh=int(nh), nl=int(nl), hi=mh, lo=ml, diff=mh - ml, se=se, z=(mh - ml) / se if se > 0 else float('nan'), G=G)


# ---------------------------------------------------------------- 1. player-game table
H = pd.read_json(REP + 'CLA-605_scripts/half.jsonl', lines=True, dtype={'gid': str, 'id': str}, convert_dates=False)
H['date'] = H['date'].astype(str).str[:10]
H = H[H.date < SEAL].copy()
H['tpa'] = H.a1 + H.a2; H['set'] = H.s1 + H.s2; H['opn'] = H.o1 + H.o2; H['pu'] = H.p1 + H.p2
TG = H.groupby(['gid', 'date', 't'], as_index=False)[['tpa', 'set', 'opn', 'pu', 'y3']].sum()
TG = TG[TG.groupby('gid').t.transform('count') == 2]
O = TG.rename(columns={'t': 'opp', 'tpa': 'atpa', 'set': 'aset', 'opn': 'aopn', 'pu': 'apu', 'y3': 'am'})
TG = TG.merge(O, on=['gid', 'date']); TG = TG[TG.t != TG.opp].sort_values(['date', 'gid', 't']).reset_index(drop=True)
TG['n'] = TG.groupby('t').cumcount()
for c in ['aset', 'atpa', 'aopn', 'am', 'set', 'tpa']:
    TG['c_' + c] = TG.groupby('t')[c].cumsum() - TG[c]
dl = TG.groupby('date').agg(s_set=('aset', 'sum'), s_tpa=('atpa', 'sum'), s_opn=('aopn', 'sum'), cnt=('aset', 'size')).sort_index()
cum = dl.cumsum().shift(1)
Lg = pd.DataFrame({'L_set': cum.s_set / cum.cnt, 'L_tpa': cum.s_tpa / cum.cnt, 'L_opn': cum.s_opn / cum.cnt, 'L_sh': cum.s_set / cum.s_tpa})
TG = TG.merge(Lg, left_on='date', right_index=True, how='left')
TG['das'] = ((TG.c_aset + 5 * TG.L_set) / (TG.n + 5)) / TG.L_set - 1
TG['dat'] = ((TG.c_atpa + 5 * TG.L_tpa) / (TG.n + 5)) / TG.L_tpa - 1
TG['dao'] = ((TG.c_aopn + 5 * TG.L_opn) / (TG.n + 5)) / TG.L_opn - 1
TG['dash'] = (TG.c_aset + 100 * TG.L_sh) / (TG.c_atpa + 100) - TG.L_sh
TG['fos'] = ((TG.c_set + 5 * TG.L_set) / (TG.n + 5)) / TG.L_set - 1
TG['fot'] = ((TG.c_tpa + 5 * TG.L_tpa) / (TG.n + 5)) / TG.L_tpa - 1
DEF = TG[['gid', 't', 'das', 'dat', 'dao', 'dash', 'n']].rename(columns={'t': 'opp', 'n': 'oppn'})
H = H.merge(TG[['gid', 't', 'opp']], on=['gid', 't'], how='left').merge(DEF, on=['gid', 'opp'], how='left')
H = H.sort_values(['date', 'gid']).reset_index(drop=True)
H['pg'] = H.groupby('id').cumcount()
H['xwo'] = H.wo36 * H.das
H['key'] = H.gid + '|' + H.n.map(nc)
RES['half'] = dict(rows=len(H), games=H.gid.nunique(), dates=H.date.nunique(), dmin=H.date.min(), dmax=H.date.max(),
                   team_games=len(TG), das_sd=float(TG[TG.n >= 5].das.std()), dat_sd=float(TG[TG.n >= 5].dat.std()),
                   r_das_dat=float(TG[TG.n >= 5][['das', 'dat']].corr().iloc[0, 1]),
                   r_wo36_t36=float(H[['wo36', 't36']].corr().iloc[0, 1]))
# first stage on this rebuild: as-of das vs set 3PA allowed tonight
e = TG[TG.n >= 5]
RES['first_stage'] = dict(n=len(e), r_das_aset=float(np.corrcoef(e.das, e.aset)[0, 1]), r_dat_atpa=float(np.corrcoef(e.dat, e.atpa)[0, 1]),
                          r_das_am=float(np.corrcoef(e.das, e.am)[0, 1]))
FEATS = ['wosh', 'wo36', 't36', 'das', 'dat', 'dao', 'dash', 'xwo']

# ---------------------------------------------------------------- 2. production forecasts (last pre-tip build)
recs = {}; nfiles = 0
for f in sorted(glob.glob(R + 'data/predictions/nba_2026-*.json')):
    day = re.search(r'nba_(\d{4}-\d\d-\d\d)', f).group(1)
    if day >= SEAL:
        continue
    try:
        d = json.load(open(f))
    except Exception:
        continue
    nfiles += 1
    for k, p in d.get('players', {}).items():
        try:
            m = p['markets']['player_threes']; pmf = m['pmf']; b = pts(p['forecast_built_at']); t = pts(p['game_tip_utc'])
        except Exception:
            continue
        if b >= t or not pmf:
            continue
        key = (str(p['event_id']), str(p['athlete_id']))
        if key not in recs or recs[key]['b'] < b:
            recs[key] = dict(b=b, pmf=pmf, mean=m.get('mean'), tot=p.get('blowout_total'), spr=p.get('blowout_spread'),
                             team=p.get('team'), lead=(t - b).total_seconds() / 60, fam=m.get('family'))
P = pd.DataFrame([dict(gid=k[0], id=k[1], pmf=v['pmf'], pmean=v['mean'], tot=v['tot'], spr=v['spr'], pteam=v['team'], lead=v['lead'], fam=v['fam']) for k, v in recs.items()])
J = H.merge(P, on=['gid', 'id'], how='inner')
RES['prod_join'] = dict(files=nfiles, forecasts=len(P), joined=len(J), games=J.gid.nunique(), dates=J.date.nunique(), dmin=J.date.min(), dmax=J.date.max(),
                        lead_median_min=float(J.lead.median()), fams=J.fam.value_counts().to_dict())
rows = []
for r in J.itertuples(index=False):
    cs = np.cumsum(r.pmf)
    for k in range(1, 7):
        if k - 1 < len(cs):
            p = 1 - cs[k - 1]
            if 0.02 <= p <= 0.98:
                rows.append((r.gid, r.id, r.date, r.t, r.opp, k, p, int(r.y3 >= k), r.pg, r.oppn, r.ymin, r.wosh, r.wo36, r.t36, r.das, r.dat, r.dao, r.dash, r.xwo))
PP = pd.DataFrame(rows, columns=['gid', 'id', 'date', 't', 'opp', 'k', 'p', 'y', 'pg', 'oppn', 'ymin'] + FEATS)
PP = PP[(PP.pg >= 5) & (PP.oppn >= 5)].dropna(subset=FEATS).reset_index(drop=True)
PP['x'] = logit(PP.p)
RES['prod_panel'] = dict(legs=len(PP), player_games=int(PP[['gid', 'id']].drop_duplicates().shape[0]), dates=PP.date.nunique(), dmin=PP.date.min(), dmax=PP.date.max())


def wf(df, feats, burn, step, gbm=True):
    dates = sorted(df.date.unique()); out = []
    for i in range(burn, len(dates), step):
        tr = df[df.date < dates[i]]; te = df[df.date.isin(dates[i:i + step])].copy()
        if len(te) == 0 or tr.y.nunique() < 2:
            continue
        mu = tr[feats].mean(); sd = tr[feats].std().replace(0, 1)
        Ztr = ((tr[feats] - mu) / sd).values; Zte = ((te[feats] - mu) / sd).values
        xtr = tr[['x']].values; xte = te[['x']].values; ytr = tr.y.values
        b = LogisticRegression(C=1e6, max_iter=1000).fit(xtr, ytr)
        te['p0'] = b.predict_proba(xte)[:, 1]; te['b_a'] = b.intercept_[0]; te['b_b'] = b.coef_[0][0]
        for j, f in enumerate(feats):
            m = LogisticRegression(C=1e6, max_iter=1000).fit(np.c_[xtr, Ztr[:, j]], ytr)
            te['q_' + f] = m.predict_proba(np.c_[xte, Zte[:, j]])[:, 1]; te['w_' + f] = m.coef_[0][1]; te['z_' + f] = Zte[:, j]
        m = LogisticRegression(C=0.05, max_iter=2000).fit(np.c_[xtr, Ztr], ytr)
        te['q_joint'] = m.predict_proba(np.c_[xte, Zte])[:, 1]
        if gbm:
            kw = dict(max_depth=3, max_iter=120, learning_rate=0.05, min_samples_leaf=40, l2_regularization=1.0, random_state=0)
            g0 = HistGradientBoostingClassifier(**kw).fit(xtr, ytr); te['q_gbm0'] = g0.predict_proba(xte)[:, 1]
            g1 = HistGradientBoostingClassifier(**kw).fit(np.c_[xtr, Ztr], ytr); te['q_gbm'] = g1.predict_proba(np.c_[xte, Zte])[:, 1]
        te['fold'] = i
        out.append(te)
    return pd.concat(out).reset_index(drop=True)


REG = {'all': lambda s: s.pr > -1, 'yes90': lambda s: s.pr >= 0.90, 'yes85': lambda s: s.pr >= 0.85,
       'no90': lambda s: s.pr <= 0.10, 'no85': lambda s: s.pr <= 0.15, 'mid': lambda s: (s.pr >= 0.35) & (s.pr <= 0.65)}


def evalwf(te, feats, gbm=True):
    out = {}
    arms = feats + ['joint'] + (['gbm0', 'gbm'] if gbm else [])
    for rn, mk in REG.items():
        s = te[mk(te)]
        if len(s) < 30:
            continue
        b0 = (s.p0 - s.y) ** 2
        cell = dict(n=len(s), dates=s.date.nunique(), games=s.gid.nunique(), yes_rate=float(s.y.mean()), price=float(s.pr.mean()), p0=float(s.p0.mean()),
                    brier_price=float(((s.pr - s.y) ** 2).mean()), brier_p0=float(b0.mean()), arms={}, terc={})
        for a in arms:
            m, se, N, G = cl_mean((s['q_' + a] - s.y) ** 2 - b0, s.date.values)
            cell['arms'][a] = dict(d1e5=round(m * 1e5, 1), se1e5=round(se * 1e5, 1), z=round(m / se, 2) if se > 0 else None)
        if gbm:
            m, se, N, G = cl_mean((s.q_gbm - s.y) ** 2 - (s.q_gbm0 - s.y) ** 2, s.date.values)
            cell['arms']['gbm_minus_gbm0'] = dict(d1e5=round(m * 1e5, 1), se1e5=round(se * 1e5, 1), z=round(m / se, 2) if se > 0 else None)
        sign = -1.0 if rn in ('no90', 'no85') else 1.0   # residual in the leg's own orientation
        rleg = sign * (s.y - s.pr)
        for f in feats:
            c = contrast(rleg.values, s['z_' + f].values, s.date.values)
            if c:
                c2 = contrast(rleg.values, s['z_' + f].values, s.gid.values)
                c['se_game'] = c2['se'] if c2 else None
                hi = s['z_' + f] > 0.43; lo = s['z_' + f] < -0.43
                c['leg_hit_hi'] = float((s.y[hi].mean() if sign > 0 else 1 - s.y[hi].mean())); c['leg_px_hi'] = float((s.pr[hi].mean() if sign > 0 else 1 - s.pr[hi].mean()))
                c['leg_hit_lo'] = float((s.y[lo].mean() if sign > 0 else 1 - s.y[lo].mean())); c['leg_px_lo'] = float((s.pr[lo].mean() if sign > 0 else 1 - s.pr[lo].mean()))
                c['ci90'] = [round(100 * (c['diff'] - 1.645 * c['se']), 2), round(100 * (c['diff'] + 1.645 * c['se']), 2)]
                cell['terc'][f] = {k: (round(v, 4) if isinstance(v, float) else v) for k, v in c.items()}
        out[rn] = cell
    return out


def perm_family(te, feat, n=400, regs=('yes90', 'yes85', 'no90', 'no85')):
    """Shuffle the opponent feature across team-games inside each date; null for max |z| over regions."""
    tg = te[['date', 'gid', 'opp', 'z_' + feat]].drop_duplicates(['gid', 'opp']).reset_index(drop=True)
    idx = te[['gid', 'opp']].merge(tg.reset_index()[['gid', 'opp', 'index']], on=['gid', 'opp'], how='left')['index'].values
    masks = {r: REG[r](te).values for r in regs}
    def stat(zv):
        zz = zv[idx]; o = {}
        for r in regs:
            mk = masks[r]; sign = -1.0 if r.startswith('no') else 1.0
            c = contrast((sign * (te.y - te.pr)).values[mk], zz[mk], te.date.values[mk])
            o[r] = c['z'] if c else 0.0
        return o
    obs = stat(tg['z_' + feat].values)
    grp = tg.groupby('date').indices; mx = []; per = {r: [] for r in regs}
    for _ in range(n):
        zv = tg['z_' + feat].values.copy()
        for d, ii in grp.items():
            zv[ii] = rng.permutation(zv[ii])
        o = stat(zv); mx.append(max(abs(v) for v in o.values()))
        for r in regs:
            per[r].append(o[r])
    mx = np.array(mx); omax = max(abs(v) for v in obs.values())
    return dict(obs_z={r: round(v, 2) for r, v in obs.items()}, null_sd={r: round(float(np.std(per[r])), 2) for r in regs},
                p_two_sided={r: round(float((np.abs(per[r]) >= abs(obs[r])).mean()), 3) for r in regs},
                obs_max_abs_z=round(omax, 2), p_family=round(float((mx >= omax).mean()), 3), null_max_q95=round(float(np.quantile(mx, 0.95)), 2), n_perm=n)


# ---------------------------------------------------------------- 3. Test P: production ladder, all slates
PP['pr'] = PP.p
teP = wf(PP, FEATS, burn=10, step=3, gbm=True)
RES['P'] = evalwf(teP, FEATS)
RES['P_meta'] = dict(test_legs=len(teP), test_dates=teP.date.nunique(), d0=teP.date.min(), d1=teP.date.max(),
                     w_first={f: round(float(teP[teP.fold == teP.fold.min()]['w_' + f].iloc[0]), 3) for f in FEATS},
                     w_last={f: round(float(teP[teP.fold == teP.fold.max()]['w_' + f].iloc[0]), 3) for f in FEATS},
                     base_ab_last=[round(float(teP[teP.fold == teP.fold.max()].b_a.iloc[0]), 3), round(float(teP[teP.fold == teP.fold.max()].b_b.iloc[0]), 3)])
RES['P_perm_das'] = perm_family(teP, 'das')
RES['P_perm_dat'] = perm_family(teP, 'dat')
# calibration bands of the raw production ladder and of the das arm
bands = [(0.02, 0.05), (0.05, 0.10), (0.10, 0.15), (0.85, 0.90), (0.90, 0.95), (0.95, 0.981)]
cal = []
for lo, hi in bands:
    s = teP[(teP.pr >= lo) & (teP.pr < hi)]
    if len(s):
        cal.append(dict(band=[lo, hi], n=len(s), rated=round(float(s.pr.mean()), 4), p0=round(float(s.p0.mean()), 4), q_das=round(float(s.q_das.mean()), 4), yes=round(float(s.y.mean()), 4),
                        brier_p0=round(float(((s.p0 - s.y) ** 2).mean()), 5), brier_das=round(float(((s.q_das - s.y) ** 2).mean()), 5), brier_joint=round(float(((s.q_joint - s.y) ** 2).mean()), 5)))
RES['P_cal'] = cal
# by rung at floors
RES['P_floor_by_rung'] = {int(k): dict(n=len(s), hit=round(float(s.y.mean()), 4), rated=round(float(s.pr.mean()), 4)) for k, s in teP[teP.pr >= 0.90].groupby('k')}
# halves by date (stability of the ceiling contrast)
dts = sorted(teP.date.unique()); half_cut = dts[len(dts) // 2]
RES['P_halves'] = {}
for nm, s in (('first', teP[teP.date < half_cut]), ('second', teP[teP.date >= half_cut])):
    o = {}
    for rn in ('no90', 'yes90', 'yes85'):
        ss = s[REG[rn](s)]; sign = -1.0 if rn.startswith('no') else 1.0
        for f in ('das', 'dat', 'wo36', 'wosh'):
            c = contrast((sign * (ss.y - ss.pr)).values, ss['z_' + f].values, ss.date.values)
            o[rn + '|' + f] = dict(diff=round(100 * c['diff'], 2), se=round(100 * c['se'], 2), nh=c['nh'], nl=c['nl']) if c else None
    RES['P_halves'][nm] = o

# ---------------------------------------------------------------- 4. Test K: Kalshi mid panel, joint and nonlinear arms
U = pd.read_json(REP + 'CLA-605_scripts/univ_half.jsonl', lines=True, dtype={'gid': str}, convert_dates=False)
U['dt'] = U['dt'].astype(str).str[:10]
U = U[U.dt < SEAL].copy(); U['w'] = U.ask - U.bid
U['key'] = U.gid + '|' + U.player.map(nc)
Hk = H.drop_duplicates('key', keep=False)[['key', 'date', 't', 'opp', 'oppn', 'pg', 'wo36', 'das', 'dat', 'dao', 'dash', 'xwo']]
U = U.merge(Hk, on='key', how='left')
RES['K_raw'] = dict(rows=len(U), joined=int(U.das.notna().sum()), dates=U.dt.nunique(), yes=int((U.side == 'yes').sum()), no=int((U.side == 'no').sum()),
                    pprot=int(U.pprot.sum()), placed=int(U.placed.sum()), tight=int((U.w <= 0.0401).sum()))
U['pr'] = np.where(U.side == 'yes', U.mid, 1 - U.mid); U['y'] = np.where(U.side == 'yes', U.hit, 1 - U.hit).astype(int)
U['x'] = logit(U.pr); U['date_game'] = U['date']; U['date'] = U['dt']
K = U[(U.w <= 0.0401) & (U.pg >= 5) & (U.oppn >= 5) & (U.chk == U.hit)].dropna(subset=FEATS + ['mid']).copy()
K = K.sort_values(['dt', 'gid', 'player', 'thr', 'placed'], ascending=[True, True, True, True, False]).drop_duplicates(['gid', 'player', 'thr']).reset_index(drop=True)
RES['K_panel'] = dict(legs=len(K), dates=K.dt.nunique(), games=K.gid.nunique(), d0=K.dt.min(), d1=K.dt.max())
teK = wf(K, FEATS, burn=6, step=1, gbm=True)
RES['K'] = evalwf(teK, FEATS)
RES['K_meta'] = dict(test_legs=len(teK), test_dates=teK.date.nunique(), d0=teK.date.min(), d1=teK.date.max(),
                     w_first={f: round(float(teK[teK.fold == teK.fold.min()]['w_' + f].iloc[0]), 3) for f in FEATS},
                     w_last={f: round(float(teK[teK.fold == teK.fold.max()]['w_' + f].iloc[0]), 3) for f in FEATS})
RES['K_perm_das'] = perm_family(teK, 'das')
# all-date descriptive cells (no fitting): leg-oriented hit vs mid vs ask by pre-registered cuts
A = U[(U.w <= 0.0401) & (U.chk == U.hit)].dropna(subset=['wo36', 'das', 'mid']).copy()
A['legpx'] = A.mid
def cell(s):
    if len(s) == 0:
        return None
    m, se, N, G = cl_mean((s.hit - s.mid).values, s.dt.values)
    return dict(n=N, dates=G, hit=round(float(s.hit.mean()), 4), mid=round(float(s.mid.mean()), 4), ask=round(float(s.ask.mean()), 4), d=round(100 * m, 2), se=round(100 * se, 2) if se == se else None)
D = {}
for nm, s in (('yes_mid90', A[(A.side == 'yes') & (A.mid >= 0.90)]), ('yes_mid85', A[(A.side == 'yes') & (A.mid >= 0.85)]), ('yes_mid80', A[(A.side == 'yes') & (A.mid >= 0.80)]),
              ('no_mid90', A[(A.side == 'no') & (A.mid >= 0.90)]), ('no_mid85', A[(A.side == 'no') & (A.mid >= 0.85)]),
              ('prot_yes', A[(A.side == 'yes') & (A.pprot)]), ('placed_yes80', A[(A.side == 'yes') & (A.placed) & (A.mid >= 0.80)]), ('placed_no90', A[(A.side == 'no') & (A.placed) & (A.mid >= 0.90)])):
    D[nm] = dict(all=cell(s), wo36_hi=cell(s[s.wo36 > 4.37]), wo36_lo=cell(s[s.wo36 <= 4.37]), t36_hi=cell(s[s.t36 > 6.5]), t36_lo=cell(s[s.t36 <= 6.5]),
                 das_hi=cell(s[s.das > 0.034]), das_mid=cell(s[(s.das <= 0.034) & (s.das > -0.036)]), das_lo=cell(s[s.das <= -0.036]))
RES['K_desc'] = D

# ---------------------------------------------------------------- 5. Test E: tail totals and spreads vs the pregame Pinnacle line in the forecast files
try:
    GL = J.groupby(['gid', 't']).agg(tot=('tot', 'median'), spr=('spr', 'median'), fm=('fm', 'first'), date=('date', 'first')).reset_index()
    sc = {}
    for gid in GL.gid.unique():
        fp = R + 'data/raw/nba_v2/summary/%s.json' % gid
        if not os.path.exists(fp):
            continue
        try:
            dd = json.load(open(fp)); cs = dd['header']['competitions'][0]['competitors']
            sc[gid] = sum(int(c['score']) for c in cs)
        except Exception:
            pass
    g = TG[(TG.n >= 5)].merge(TG[['gid', 't', 'n', 'das', 'dat', 'dash', 'fos', 'fot']].rename(columns={'t': 'opp', 'n': 'n2', 'das': 'das2', 'dat': 'dat2', 'dash': 'dash2', 'fos': 'fos2', 'fot': 'fot2'}), on=['gid', 'opp'])
    g = g[(g.n2 >= 5) & (g.t < g.opp)].copy()
    g['gwo'] = (g.fos + g.das2 + g.fos2 + g.das) / 2; g['g3'] = (g.fot + g.dat2 + g.fot2 + g.dat) / 2
    g = g.merge(GL[['gid', 't', 'tot', 'spr', 'fm']], on=['gid', 't'], how='inner')
    g['total'] = g.gid.map(sc); g = g.dropna(subset=['tot', 'total', 'spr', 'fm']).copy()
    g['rt'] = g.total - g.tot; g['rm'] = g.fm + g.spr      # margin vs spread (team t, spread is t-relative)
    E = dict(games=len(g), dates=g.date.nunique(), d0=g.date.min(), d1=g.date.max(), mean_rt=round(float(g.rt.mean()), 2), sd_rt=round(float(g.rt.std()), 2), sd_rm=round(float(g.rm.std()), 2))
    def perm_r(a, b, n=2000):
        r = np.corrcoef(a, b)[0, 1]; nul = np.array([np.corrcoef(rng.permutation(a), b)[0, 1] for _ in range(n)])
        return round(float(r), 3), round(float((np.abs(nul) >= abs(r)).mean()), 3)
    E['r'] = {'gwo~rt': perm_r(g.gwo.values, g.rt.values), 'gwo~|rt|': perm_r(g.gwo.values, g.rt.abs().values), 'g3~rt': perm_r(g.g3.values, g.rt.values),
              'g3~|rt|': perm_r(g.g3.values, g.rt.abs().values), 'gwo~|rm|': perm_r(g.gwo.values, g.rm.abs().values), 'gwo~line': perm_r(g.gwo.values, g.tot.values)}
    ds = sorted(g.date.unique()); hc = ds[len(ds) // 2]
    E['halves'] = {nm: dict(n=len(s), r_gwo_abs_rt=round(float(np.corrcoef(s.gwo, s.rt.abs())[0, 1]), 3), r_gwo_rt=round(float(np.corrcoef(s.gwo, s.rt)[0, 1]), 3)) for nm, s in (('first', g[g.date < hc]), ('second', g[g.date >= hc]))}
    # as-of terciles: cut points from games strictly before each date
    g = g.sort_values('date').reset_index(drop=True); ter = []
    for i, r in g.iterrows():
        prev = g[g.date < r.date].gwo
        ter.append(np.nan if len(prev) < 30 else (0 if r.gwo <= prev.quantile(1 / 3) else (2 if r.gwo > prev.quantile(2 / 3) else 1)))
    g['ter'] = ter; gt = g.dropna(subset=['ter'])
    E['asof_tercile'] = {}
    for tname, s in gt.groupby('ter'):
        E['asof_tercile'][int(tname)] = dict(n=len(s), mean_rt=round(float(s.rt.mean()), 2), sd_rt=round(float(s.rt.std()), 2),
            no_over_p20=round(float((s.rt < 20).mean()), 4), no_over_p25=round(float((s.rt < 25).mean()), 4), yes_over_m20=round(float((s.rt > -20).mean()), 4), yes_over_m25=round(float((s.rt > -25).mean()), 4),
            abs20=round(float((s.rt.abs() >= 20).mean()), 4), abs15=round(float((s.rt.abs() >= 15).mean()), 4), no_cover20=round(float((s.rm.abs() < 20).mean()), 4))
    E['asof_tercile_n'] = len(gt)
    RES['E'] = E
except Exception as ex:
    RES['E'] = dict(error=repr(ex))

json.dump(RES, open(OUT + 'cla907_results.json', 'w'), indent=1, default=str)
teP.drop(columns=[c for c in teP.columns if c.startswith('w_')]).to_json(OUT + 'wf_prod_ladder.jsonl', orient='records', lines=True, double_precision=5)
teK.drop(columns=[c for c in teK.columns if c.startswith('w_')]).to_json(OUT + 'wf_kalshi_mid.jsonl', orient='records', lines=True, double_precision=5)
print(json.dumps({k: RES[k] for k in ('half', 'first_stage', 'prod_join', 'prod_panel', 'P_meta', 'K_raw', 'K_panel', 'K_meta')}, default=str))
