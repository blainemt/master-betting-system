#!/usr/bin/env python3
"""CLA-136 evaluation: chronological walk-forward test of yards-before-contact twins on NFL rushing legs
and NFL tail-total / spread booster legs. Read-only; writes eval_*.csv / eval_results.json beside this file.
Run cla136_build.py first."""
import json
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

ROOT = '/workspace/master-betting/'
OUT = ROOT + 'research/claude_architect/reports/CLA-136_scripts/'
pan = pd.read_csv(OUT + 'panel.csv')
BASE = ['vol4', 'vol8', 'm8', 'md8', 'mx8', 'sh4', 'sn1', 'snt', 'eff', 'fav', 'tot', 'dopp', 'deff', 'vac', 'home', 'indoor', 'itt']
RUNGS = [20, 25, 30, 40, 50, 60, 75, 100, 125, 150]
TEST = [2022, 2023, 2024, 2025, 2026]
FEATS = ['o_ypc8', 'mate_ypc8', 'o_fd8', 'o_epa8', 'o_x10_8', 'o_grind8', 'd_ypc8', 'd_fd8', 'd_epa8', 'd_grind8',
         'm_ypc8', 'm_mate8', 'm_fd8', 'm_epa8', 'm_grind8']
ALLSET = ['mate_ypc8', 'o_fd8', 'o_epa8', 'o_grind8', 'd_ypc8', 'd_fd8', 'd_epa8']
PBPF = ['po_stuff8', 'po_ly8', 'po_ofy8', 'pd_stuff8', 'pd_ly8', 'pm_stuff8', 'pm_ly8', 'pm_ofy8', 'pl_stuff', 'pl_ly', 'pl_ofy']
RES = dict()


def lr():
    return LogisticRegression(C=1.0, max_iter=5000)


# ---------------- walk-forward fits ----------------
tidx = pan.index[pan.s.isin(TEST)]
P0 = pd.DataFrame(index=tidx, columns=RUNGS, dtype=float)
P1 = dict((f, pd.DataFrame(index=tidx, columns=RUNGS, dtype=float)) for f in FEATS + ['ALL'])
Z = pd.DataFrame(index=tidx, columns=FEATS, dtype=float)
T = pd.DataFrame(index=tidx, columns=FEATS, dtype=float)
for S in TEST:
    tr = pan[pan.s < S]
    te = pan[pan.s == S]
    mu = tr[BASE + FEATS].mean()
    sd = tr[BASE + FEATS].std()
    Xtr = ((tr[BASE].fillna(mu[BASE]) - mu[BASE]) / sd[BASE]).values
    Xte = ((te[BASE].fillna(mu[BASE]) - mu[BASE]) / sd[BASE]).values
    ztr = ((tr[FEATS] - mu[FEATS]) / sd[FEATS])
    zte = ((te[FEATS] - mu[FEATS]) / sd[FEATS])
    Z.loc[te.index, FEATS] = zte.values
    for f in FEATS:
        c1, c2 = tr[f].quantile(1 / 3), tr[f].quantile(2 / 3)
        T.loc[te.index, f] = np.where(te[f].isna(), np.nan, (te[f] > c1).astype(int) + (te[f] > c2).astype(int))
    for k in RUNGS:
        ytr = (tr.ry >= k).astype(int).values
        P0.loc[te.index, k] = lr().fit(Xtr, ytr).predict_proba(Xte)[:, 1]
        for f in FEATS + ['ALL']:
            cols = [f] if f != 'ALL' else ALLSET
            A = np.hstack([Xtr, ztr[cols].fillna(0).values])
            B = np.hstack([Xte, zte[cols].fillna(0).values])
            P1[f].loc[te.index, k] = lr().fit(A, ytr).predict_proba(B)[:, 1]
tp = pan.loc[tidx]
wkc = tp.wk.values


def pick_floor(P, thr, rungs=(20, 25, 30, 40, 50, 60)):
    A = P[list(rungs)].values
    ok = A >= thr
    has = ok.any(1)
    last = ok.shape[1] - 1 - np.argmax(ok[:, ::-1], axis=1)
    return np.where(has, np.array(rungs)[last], np.nan)


def pick_ceil(P, thr, rungs=(50, 60, 75, 100, 125, 150)):
    A = P[list(rungs)].values
    ok = A <= 1 - thr
    has = ok.any(1)
    first = np.argmax(ok, axis=1)
    return np.where(has, np.array(rungs)[first], np.nan)


def at(P, ks):
    out = np.full(len(ks), np.nan)
    for k in RUNGS:
        m = ks == k
        out[m] = P[k].values[m]
    return out


def legs(cls, Psel):
    """returns (mask of rows in class, rung per row, side) using Psel for selection"""
    if cls[0] == 'F':
        ks = pick_floor(Psel, int(cls[1:]) / 100.0)
        return ~np.isnan(ks), ks, 'yes'
    if cls[0] == 'C':
        ks = pick_ceil(Psel, int(cls[1:]) / 100.0)
        return ~np.isnan(ks), ks, 'no'
    ks = np.full(len(Psel), float(cls[1:]))
    return np.ones(len(Psel), bool), ks, 'yes'


def legvals(ks, side, P):
    p = at(P, ks)
    y = (tp.ry.values >= ks).astype(float)
    if side == 'no':
        return 1 - y, 1 - p
    return y, p


def csum_se(d, cl):
    d = np.asarray(d, float)
    g = pd.Series(d - d.mean()).groupby(np.asarray(cl)).sum()
    return float(np.sqrt((g ** 2).sum()) / len(d))


def slope(r, z, cl):
    m = ~np.isnan(z)
    r, z, cl = r[m], z[m], cl[m]
    if len(r) < 30:
        return np.nan, np.nan, len(r)
    zc = z - z.mean()
    b = (zc * r).sum() / (zc ** 2).sum()
    e = r - r.mean() - b * zc
    g = pd.Series(zc * e).groupby(cl).sum()
    return float(b), float(np.sqrt((g ** 2).sum()) / (zc ** 2).sum()), int(len(r))


CLASSES = ['F90', 'F85', 'F80', 'C90', 'C95', 'B100', 'B125']
rows = []
terc = []
sel = []
for cls in CLASSES:
    m, ks, side = legs(cls, P0)
    y, p0 = legvals(ks, side, P0)
    for f in FEATS + ['ALL']:
        _, p1 = legvals(ks, side, P1[f])
        mm = m.copy()
        d = (p1[mm] - y[mm]) ** 2 - (p0[mm] - y[mm]) ** 2
        ll0 = -(y[mm] * np.log(np.clip(p0[mm], 1e-6, 1)) + (1 - y[mm]) * np.log(np.clip(1 - p0[mm], 1e-6, 1)))
        ll1 = -(y[mm] * np.log(np.clip(p1[mm], 1e-6, 1)) + (1 - y[mm]) * np.log(np.clip(1 - p1[mm], 1e-6, 1)))
        rec = dict(cls=cls, f=f, n=int(mm.sum()), weeks=int(len(set(wkc[mm]))), hit=y[mm].mean(), exp0=p0[mm].mean(), exp1=p1[mm].mean(),
                   br0=((p0[mm] - y[mm]) ** 2).mean(), br1=((p1[mm] - y[mm]) ** 2).mean(), dB=d.mean(), dB_se=csum_se(d, wkc[mm]),
                   dLL=(ll1 - ll0).mean(), dLL_se=csum_se(ll1 - ll0, wkc[mm]))
        if f != 'ALL':
            z = Z[f].values
            b, se, nn = slope((y - p0)[mm], z[mm], wkc[mm])
            rec.update(slope=b, slope_se=se, slope_z=(b / se if se and se > 0 else np.nan), n_feat=nn)
            bys = []
            for S in TEST:
                ms = mm & (tp.s.values == S)
                bs, ses, ns = slope((y - p0)[ms], z[ms], wkc[ms])
                bys.append(None if np.isnan(bs) else round(bs, 4))
            rec['slope_by_season'] = bys
            tt = T[f].values
            for j in (0, 1, 2):
                mj = mm & (tt == j)
                if mj.sum():
                    terc.append(dict(cls=cls, f=f, terc=j, n=int(mj.sum()), hit=y[mj].mean(), exp0=p0[mj].mean(), exp1=p1[mj].mean(),
                                     gap0=(y[mj] - p0[mj]).mean()))
        # selection swap test: legs chosen under the augmented model vs the baseline
        m1, ks1, _ = legs(cls, P1[f])
        if cls[0] in 'FC':
            y1, _ = legvals(ks1, side, P0)
            same = m & m1 & (ks == ks1)
            add = m1 & ~same
            drop = m & ~same
            sel.append(dict(cls=cls, f=f, n_base=int(m.sum()), hit_base=y[m].mean(), n_aug=int(m1.sum()), hit_aug=y1[m1].mean(),
                            n_add=int(add.sum()), hit_add=(y1[add].mean() if add.sum() else np.nan),
                            n_drop=int(drop.sum()), hit_drop=(y[drop].mean() if drop.sum() else np.nan)))
        rows.append(rec)
ev = pd.DataFrame(rows)
ev.to_csv(OUT + 'eval_ms.csv', index=False)
tv = pd.DataFrame(terc)
tv.to_csv(OUT + 'eval_ms_terciles.csv', index=False)
sv = pd.DataFrame(sel)
sv.to_csv(OUT + 'eval_ms_selection.csv', index=False)
pd.set_option('display.width', 250)
pd.set_option('display.max_rows', 400)
print('=== A. multi-season twins, test seasons 2022-2026 ===')
print(ev[['cls', 'f', 'n', 'weeks', 'hit', 'exp0', 'br0', 'dB', 'dB_se', 'slope', 'slope_se', 'slope_z', 'slope_by_season']].round(5).to_string(index=False))
print('--- selection swap ---')
print(sv[sv.f.isin(['m_ypc8', 'm_mate8', 'm_fd8', 'm_epa8', 'm_grind8', 'mate_ypc8', 'd_ypc8', 'ALL'])].round(4).to_string(index=False))
print('--- terciles (key features) ---')
print(tv[tv.f.isin(['m_ypc8', 'm_mate8', 'm_grind8', 'mate_ypc8', 'o_fd8', 'd_ypc8']) & tv.cls.isin(['F90', 'F85', 'C90', 'B100'])].round(4).to_string(index=False))

# baseline calibration buckets (all rung-rows)
cal = []
for nm, P in (('base', P0), ('aug_ALL', P1['ALL'])):
    pp = np.concatenate([P[k].values for k in RUNGS])
    yy = np.concatenate([(tp.ry.values >= k).astype(float) for k in RUNGS])
    edges = [0, .02, .05, .10, .20, .35, .50, .65, .80, .85, .90, .95, 1.0001]
    for a, b in zip(edges[:-1], edges[1:]):
        mk = (pp >= a) & (pp < b)
        if mk.sum():
            cal.append(dict(model=nm, lo=a, hi=min(b, 1.0), n=int(mk.sum()), mean_p=pp[mk].mean(), hit=yy[mk].mean(), brier=((pp[mk] - yy[mk]) ** 2).mean()))
    cal.append(dict(model=nm, lo=0, hi=1, n=len(pp), mean_p=pp.mean(), hit=yy.mean(), brier=((pp - yy) ** 2).mean()))
cv = pd.DataFrame(cal)
cv.to_csv(OUT + 'eval_calibration.csv', index=False)
print('--- calibration buckets ---')
print(cv.round(4).to_string(index=False))
# per-season class table for the baseline
ps = []
for cls in CLASSES:
    m, ks, side = legs(cls, P0)
    y, p0 = legvals(ks, side, P0)
    for S in TEST:
        ms = m & (tp.s.values == S)
        if ms.sum():
            ps.append(dict(cls=cls, s=S, n=int(ms.sum()), hit=y[ms].mean(), exp0=p0[ms].mean(), brier=((p0[ms] - y[ms]) ** 2).mean()))
    if cls[0] in 'FC':
        vc = pd.Series(ks[m]).value_counts().sort_index()
        print(cls, 'rung mix', dict((int(a), int(b)) for a, b in vc.items()))
psv = pd.DataFrame(ps)
psv.to_csv(OUT + 'eval_base_by_season.csv', index=False)
print(psv.round(4).to_string(index=False))

# ---------------- B. 2026 play-level twins ----------------
print('=== B. 2026 play-by-play twins (test season 2026 only; baseline trained 2020-2025) ===')
is26 = (tp.s.values == 2026)
rb = []
for cls in CLASSES + ['ALLR']:
    if cls == 'ALLR':
        continue
    m, ks, side = legs(cls, P0)
    y, p0 = legvals(ks, side, P0)
    for f in PBPF:
        x = tp[f].values.astype(float)
        mm = m & is26 & ~np.isnan(x)
        if mm.sum() < 30:
            rb.append(dict(cls=cls, f=f, n=int(mm.sum())))
            continue
        z = (x - np.nanmean(x[is26])) / np.nanstd(x[is26])
        b, se, nn = slope((y - p0)[mm], z[mm], wkc[mm])
        q1, q2 = np.nanquantile(x[mm], 1 / 3), np.nanquantile(x[mm], 2 / 3)
        lo, hi = mm & (x <= q1), mm & (x > q2)
        rb.append(dict(cls=cls, f=f, n=int(mm.sum()), weeks=int(len(set(wkc[mm]))), hit=y[mm].mean(), exp0=p0[mm].mean(), slope=b, slope_se=se,
                       slope_z=b / se if se else np.nan, n_lo=int(lo.sum()), hit_lo=y[lo].mean(), exp_lo=p0[lo].mean(),
                       n_hi=int(hi.sum()), hit_hi=y[hi].mean(), exp_hi=p0[hi].mean()))
rbv = pd.DataFrame(rb)
rbv.to_csv(OUT + 'eval_pbp26.csv', index=False)
print(rbv.round(4).to_string(index=False))
# pooled rung-rows slope for 2026 (all rungs stacked), clustered by week
st = []
for f in PBPF:
    x = tp[f].values.astype(float)
    z = (x - np.nanmean(x[is26])) / np.nanstd(x[is26])
    R = []
    Zs = []
    C = []
    for k in RUNGS:
        mm = is26 & ~np.isnan(x)
        R.append(((tp.ry.values >= k).astype(float) - P0[k].values)[mm])
        Zs.append(z[mm])
        C.append(wkc[mm])
    b, se, nn = slope(np.concatenate(R), np.concatenate(Zs), np.concatenate(C))
    st.append(dict(f=f, n_rung_rows=nn, slope=b, slope_se=se, z=b / se))
print(pd.DataFrame(st).round(4).to_string(index=False))

# ---------------- C. twin validity and persistence ----------------
print('=== C. validity and persistence ===')
ms = pd.read_csv(OUT + 'tg_ms.csv')
tgp = pd.read_csv(OUT + 'tg_pbp26.csv')
# persistence: first 8 games vs the rest, by team-season
def split_half(df, key, cols, den='car'):
    out = []
    for (s, k), g in df.sort_values('t').groupby(['s', key]):
        a, b = g.iloc[:8], g.iloc[8:]
        if len(b) < 5:
            continue
        r = dict(s=s, k=k)
        for c in cols:
            r[c + '_a'] = a[c].sum() / a[den].sum()
            r[c + '_b'] = b[c].sum() / b[den].sum()
        out.append(r)
    return pd.DataFrame(out)
per = []
for key, lab in (('tm', 'offence'), ('opp', 'defence')):
    h = split_half(ms, key, ['yds', 'fd', 'epa', 'x10'])
    for c in ['yds', 'fd', 'epa', 'x10']:
        per.append(dict(side=lab, metric=c + '/carry', src='weekly 2020-26', n=len(h), r=np.corrcoef(h[c + '_a'], h[c + '_b'])[0, 1]))
    h2 = split_half(tgp, key, ['stuff', 'ly', 'ofy', 'p4', 'tfl', 'yds'])
    for c in ['stuff', 'ly', 'ofy', 'p4', 'tfl', 'yds']:
        per.append(dict(side=lab, metric=c + '/carry', src='pbp 2026', n=len(h2), r=np.corrcoef(h2[c + '_a'], h2[c + '_b'])[0, 1]))
pv = pd.DataFrame(per)
pv.to_csv(OUT + 'eval_persistence.csv', index=False)
print(pv.round(3).to_string(index=False))
# next-game first stage: as-of twin vs realised same-game rate (team-game level)
fs = []
tgp['stuff_g'] = tgp.stuff / tgp.car
tgp['ly_g'] = tgp.ly / tgp.car
tgp['ypc_g'] = tgp.yds / tgp.car
for a, b in (('po_stuff8', 'stuff_g'), ('pd_stuff8', 'stuff_g'), ('po_ly8', 'ly_g'), ('pd_ly8', 'ly_g'), ('po_ly8', 'ypc_g'), ('po_yds8', 'ypc_g'), ('pd_yds8', 'ypc_g'), ('po_ofy8', 'ypc_g')):
    d = tgp[[a, b]].dropna()
    fs.append(dict(asof=a, realised=b, n=len(d), r=np.corrcoef(d[a], d[b])[0, 1]))
ms['ypc_g'] = ms.yds / ms.car
ms['fd_g'] = ms.fd / ms.car
for a, b in (('o_ypc8', 'ypc_g'), ('d_ypc8', 'ypc_g'), ('o_fd8', 'fd_g'), ('d_fd8', 'fd_g'), ('o_epa8', 'ypc_g'), ('o_grind8', 'ypc_g')):
    d = ms[[a, b]].dropna()
    fs.append(dict(asof=a, realised=b, n=len(d), r=np.corrcoef(d[a], d[b])[0, 1]))
fsv = pd.DataFrame(fs)
fsv.to_csv(OUT + 'eval_first_stage.csv', index=False)
print(fsv.round(3).to_string(index=False))
# PFF snapshot cross-check (single snapshot of 2026-12-26: descriptive only, leaks results)
pff = pd.read_csv(ROOT + 'data/_guardian_paid_feeds/pff/2026-12-26/offense_blocking.csv')
ol = pff[pff.position.isin(['T', 'G', 'C'])].copy()
ol['wt'] = ol.snap_counts_run_block
ol['gw'] = ol.grades_run_block * ol.wt
tgrade = (ol.groupby('team_name').gw.sum() / ol.groupby('team_name').wt.sum()).rename('pff_rb')
mp = dict(ARZ='ARI', BLT='BAL', CLV='CLE', HST='HOU')
tgrade.index = [mp.get(t, t) for t in tgrade.index]
sea = tgp.groupby('tm')[['car', 'yds', 'stuff', 'ly', 'ofy', 'p4', 'tfl']].sum()
for c in ['yds', 'stuff', 'ly', 'ofy', 'p4', 'tfl']:
    sea[c + '_r'] = sea[c] / sea.car
w26 = ms[ms.s == 2026].groupby('tm')[['car', 'fd', 'epa', 'x10']].sum()
sea['fd_r'] = w26.fd / w26.car
sea['epa_r'] = w26.epa / w26.car
sea['x10_r'] = w26.x10 / w26.car
j = sea.join(tgrade, how='inner')
print('PFF join teams', len(j), 'unmatched PFF', sorted(set(tgrade.index) - set(sea.index)))
pf = []
for c in ['ly_r', 'stuff_r', 'p4_r', 'tfl_r', 'yds_r', 'ofy_r', 'fd_r', 'epa_r', 'x10_r']:
    pf.append(dict(metric=c, n=len(j), pearson=np.corrcoef(j[c], j.pff_rb)[0, 1], spearman=j[c].rank().corr(j.pff_rb.rank())))
pfv = pd.DataFrame(pf)
pfv.to_csv(OUT + 'eval_pff_crosscheck.csv', index=False)
print(pfv.round(3).to_string(index=False))

# ---------------- D. tail-total and spread booster legs ----------------
print('=== D. NFL tail-total / spread legs (CLA-086 walk-forward legs, 2020-2026) ===')
tl = pd.read_json(ROOT + 'research/claude_architect/reports/CLA-086_scripts/nfl_wf_legs.jsonl', lines=True)
ms['m_ypc'] = ms.o_ypc8 + ms.d_ypc8
ms['m_fd'] = ms.o_fd8 + ms.d_fd8
ms['m_epa'] = ms.o_epa8 + ms.d_epa8
ms['m_grind'] = ms.o_grind8 + ms.d_grind8
gg = ms.groupby('g').agg(nt=('tm', 'size'), G_ypc=('m_ypc', 'sum'), G_fd=('m_fd', 'sum'), G_epa=('m_epa', 'sum'), G_grind=('m_grind', 'sum'),
                         D_ypc=('m_ypc', lambda v: abs(v.iloc[0] - v.iloc[-1])), D_epa=('m_epa', lambda v: abs(v.iloc[0] - v.iloc[-1])),
                         nna=('m_ypc', lambda v: v.isna().sum()))
gg = gg[(gg.nt == 2) & (gg.nna == 0)]
tgp['pm_stuff'] = tgp.po_stuff8 + tgp.pd_stuff8
tgp['pm_ly'] = tgp.po_ly8 + tgp.pd_ly8
g26 = tgp.groupby('g').agg(nt=('tm', 'size'), G_stuff=('pm_stuff', 'sum'), G_ly=('pm_ly', 'sum'), nna=('pm_stuff', lambda v: v.isna().sum()))
g26 = g26[(g26.nt == 2) & (g26.nna == 0)][['G_stuff', 'G_ly']]
tl = tl[tl.s >= 2020].merge(gg, left_on='g', right_index=True, how='inner').merge(g26, left_on='g', right_index=True, how='left')
tl['wkc'] = tl.g.str.slice(0, 7)
tl['grp'] = tl.c.str.slice(0, 2)
tl['r'] = tl.y - tl.p0
td = []
for grp, sub in list(tl.groupby('grp')) + [('TC90+', tl[(tl.grp == 'TC') & (tl.p0 >= .9)]), ('TF90+', tl[(tl.grp == 'TF') & (tl.p0 >= .9)]),
                                           ('SF90+', tl[(tl.grp == 'SF') & (tl.p0 >= .9)]), ('SD90+', tl[(tl.grp == 'SD') & (tl.p0 >= .9)])]:
    for f in ['G_ypc', 'G_fd', 'G_epa', 'G_grind', 'D_ypc', 'D_epa', 'G_stuff', 'G_ly']:
        x = sub[f].values.astype(float)
        z = (x - np.nanmean(x)) / np.nanstd(x)
        b, se, nn = slope(sub.r.values, z, sub.wkc.values)
        mk = ~np.isnan(x)
        q1, q2 = np.nanquantile(x, 1 / 3), np.nanquantile(x, 2 / 3)
        lo, hi = mk & (x <= q1), mk & (x > q2)
        td.append(dict(grp=grp, f=f, n=nn, games=int(sub.g[mk].nunique()), hit=sub.y[mk].mean(), exp0=sub.p0[mk].mean(),
                       brier0=((sub.p0[mk] - sub.y[mk]) ** 2).mean(), slope=b, slope_se=se, z=(b / se if se else np.nan),
                       hit_lo=sub.y[lo].mean(), exp_lo=sub.p0[lo].mean(), n_lo=int(lo.sum()), hit_hi=sub.y[hi].mean(), exp_hi=sub.p0[hi].mean(), n_hi=int(hi.sum())))
tdv = pd.DataFrame(td)
tdv.to_csv(OUT + 'eval_tail.csv', index=False)
print(tdv.round(4).to_string(index=False))
# walk-forward logit-shift for tail legs: fit shift on seasons < S, test on S (2022-2026), features G_ypc and D_ypc
wf = []
for grp in ['TC', 'TF', 'SF', 'SD']:
    for f in ['G_ypc', 'G_epa', 'D_ypc']:
        d0 = []
        cl = []
        for S in TEST:
            tr = tl[(tl.grp == grp) & (tl.s < S)]
            te = tl[(tl.grp == grp) & (tl.s == S)]
            mu, sdv = tr[f].mean(), tr[f].std()
            lo_tr = np.log(np.clip(tr.p0, 1e-4, 1 - 1e-4) / (1 - np.clip(tr.p0, 1e-4, 1 - 1e-4)))
            lo_te = np.log(np.clip(te.p0, 1e-4, 1 - 1e-4) / (1 - np.clip(te.p0, 1e-4, 1 - 1e-4)))
            mA = LogisticRegression(C=1e6, max_iter=5000).fit(np.c_[lo_tr], tr.y)
            mB = LogisticRegression(C=1e6, max_iter=5000).fit(np.c_[lo_tr, (tr[f] - mu) / sdv], tr.y)
            pa = mA.predict_proba(np.c_[lo_te])[:, 1]
            pb = mB.predict_proba(np.c_[lo_te, (te[f] - mu) / sdv])[:, 1]
            d0.append((pb - te.y.values) ** 2 - (pa - te.y.values) ** 2)
            cl.append(te.wkc.values)
        d0 = np.concatenate(d0)
        cl = np.concatenate(cl)
        wf.append(dict(grp=grp, f=f, n=len(d0), dB=d0.mean(), dB_se=csum_se(d0, cl), z=d0.mean() / csum_se(d0, cl)))
wfv = pd.DataFrame(wf)
wfv.to_csv(OUT + 'eval_tail_wf.csv', index=False)
print(wfv.round(6).to_string(index=False))
print('done')
