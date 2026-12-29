#!/usr/bin/env python3
"""CLA-136 follow-up: (1) multi-season PLAYER-level twins from the weekly files (non-explosive yards per carry,
explosive dependence, own grind rate) through the same walk-forward harness; (2) robustness of the 2026
player stuff-rate result (player clusters, fixed thresholds, halves, controls, expanding-cut veto);
(3) real placed Kalshi rushing legs joined to the twins. Read-only; writes eval_followup_*.csv here."""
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
pd.set_option('display.width', 250)
pd.set_option('display.max_rows', 400)

# ---- player-level weekly twins ----
fr = []
for s in range(2020, 2027):
    fn = ROOT + ('data/raw/nfl_week_%d.csv' % s if s < 2026 else 'data/_guardian_backfill/2026-12-26/nfl/nfl_week_2026.csv')
    fr.append(pd.read_csv(fn, low_memory=False, usecols=['player_id', 'player_display_name', 'position', 'season', 'week', 'game_id', 'carries',
                                                         'rushing_yards', 'rushing_first_downs', 'rushing_10', 'rushing_20']))
wk = pd.concat(fr, ignore_index=True)
r = wk[wk.position.isin(['RB', 'FB']) & (wk.carries > 0)].rename(columns=dict(player_id='pid', game_id='g', season='s', week='w', carries='car',
                                                                             rushing_yards='yds', rushing_first_downs='fd', rushing_10='x10', rushing_20='x20'))
r = r.sort_values(['pid', 's', 'w']).reset_index(drop=True)
grp = r.groupby(['pid', 's'])
for c in ('car', 'yds', 'fd', 'x10', 'x20'):
    r['w_' + c] = grp[c].transform(lambda v: v.shift(1).rolling(8, min_periods=1).sum())
ok = r.w_car >= 30
expy = 10 * (r.w_x10 - r.w_x20) + 20 * r.w_x20
r['pl_nx8'] = np.where(ok, (r.w_yds - expy) / (r.w_car - r.w_x10), np.nan)       # upper bound on yards per non-explosive carry
r['pl_x10_8'] = np.where(ok, r.w_x10 / r.w_car, np.nan)
r['pl_grind8'] = np.where(ok, (r.w_fd - r.w_x10) / r.w_car, np.nan)
r['pl_expdep8'] = np.where(ok & (r.w_yds > 0), expy / r.w_yds.clip(lower=1), np.nan)  # lower bound on share of yards from 10+ runs
NEWF = ['pl_nx8', 'pl_x10_8', 'pl_grind8', 'pl_expdep8']
pan = pan.merge(r[['pid', 'g'] + NEWF], on=['pid', 'g'], how='left')
print('coverage', pan[NEWF].notna().mean().round(3).to_dict())
print(pan[NEWF].describe().T[['count', 'mean', 'std']].round(4))
c26 = pan[(pan.s == 2026)]
print('2026 player-level twin validity (as-of rows): n', int(c26[['pl_nx8', 'pl_ly']].dropna().shape[0]))
for a, b in (('pl_nx8', 'pl_ly'), ('pl_nx8', 'pl_stuff'), ('pl_expdep8', 'pl_stuff'), ('pl_expdep8', 'pl_ofy'), ('pl_x10_8', 'pl_ofy'), ('pl_grind8', 'pl_stuff'), ('pl_grind8', 'pl_ly'), ('eff', 'pl_stuff'), ('eff', 'pl_ly')):
    d = c26[[a, b]].dropna()
    print('  corr', a, b, round(np.corrcoef(d[a], d[b])[0, 1], 3), 'n', len(d))


def lr():
    return LogisticRegression(C=1.0, max_iter=5000)


tidx = pan.index[pan.s.isin(TEST)]
P0 = pd.DataFrame(index=tidx, columns=RUNGS, dtype=float)
P1 = dict((f, pd.DataFrame(index=tidx, columns=RUNGS, dtype=float)) for f in NEWF)
Z = pd.DataFrame(index=tidx, columns=NEWF, dtype=float)
T = pd.DataFrame(index=tidx, columns=NEWF, dtype=float)
for S in TEST:
    tr = pan[pan.s < S]
    te = pan[pan.s == S]
    mu = tr[BASE + NEWF].mean()
    sd = tr[BASE + NEWF].std()
    Xtr = ((tr[BASE].fillna(mu[BASE]) - mu[BASE]) / sd[BASE]).values
    Xte = ((te[BASE].fillna(mu[BASE]) - mu[BASE]) / sd[BASE]).values
    ztr = (tr[NEWF] - mu[NEWF]) / sd[NEWF]
    zte = (te[NEWF] - mu[NEWF]) / sd[NEWF]
    Z.loc[te.index, NEWF] = zte.values
    for f in NEWF:
        c1, c2 = tr[f].quantile(1 / 3), tr[f].quantile(2 / 3)
        T.loc[te.index, f] = np.where(te[f].isna(), np.nan, (te[f] > c1).astype(int) + (te[f] > c2).astype(int))
    for k in RUNGS:
        ytr = (tr.ry >= k).astype(int).values
        P0.loc[te.index, k] = lr().fit(Xtr, ytr).predict_proba(Xte)[:, 1]
        for f in NEWF:
            A = np.hstack([Xtr, ztr[[f]].fillna(0).values])
            B = np.hstack([Xte, zte[[f]].fillna(0).values])
            P1[f].loc[te.index, k] = lr().fit(A, ytr).predict_proba(B)[:, 1]
tp = pan.loc[tidx]
wkc = tp.wk.values
pidc = tp.pid.values


def pick_floor(P, thr, rungs=(20, 25, 30, 40, 50, 60)):
    A = P[list(rungs)].values
    okk = A >= thr
    has = okk.any(1)
    last = okk.shape[1] - 1 - np.argmax(okk[:, ::-1], axis=1)
    return np.where(has, np.array(rungs)[last], np.nan)


def pick_ceil(P, thr, rungs=(50, 60, 75, 100, 125, 150)):
    A = P[list(rungs)].values
    okk = A <= 1 - thr
    has = okk.any(1)
    return np.where(has, np.array(rungs)[np.argmax(okk, axis=1)], np.nan)


def at(P, ks):
    out = np.full(len(ks), np.nan)
    for k in RUNGS:
        m = ks == k
        out[m] = P[k].values[m]
    return out


def legs(cls):
    if cls[0] == 'F':
        ks = pick_floor(P0, int(cls[1:]) / 100.0)
        return ~np.isnan(ks), ks, 'yes'
    if cls[0] == 'C':
        ks = pick_ceil(P0, int(cls[1:]) / 100.0)
        return ~np.isnan(ks), ks, 'no'
    return np.ones(len(P0), bool), np.full(len(P0), float(cls[1:])), 'yes'


def legvals(ks, side, P):
    p = at(P, ks)
    y = (tp.ry.values >= ks).astype(float)
    return (1 - y, 1 - p) if side == 'no' else (y, p)


def csum_se(d, cl):
    d = np.asarray(d, float)
    g = pd.Series(d - d.mean()).groupby(np.asarray(cl)).sum()
    return float(np.sqrt((g ** 2).sum()) / len(d))


def slope(rr, z, cl):
    m = ~np.isnan(z)
    rr, z, cl = rr[m], z[m], cl[m]
    if len(rr) < 30:
        return np.nan, np.nan, len(rr)
    zc = z - z.mean()
    b = (zc * rr).sum() / (zc ** 2).sum()
    e = rr - rr.mean() - b * zc
    g = pd.Series(zc * e).groupby(cl).sum()
    return float(b), float(np.sqrt((g ** 2).sum()) / (zc ** 2).sum()), int(len(rr))


CLASSES = ['F90', 'F85', 'F80', 'C90', 'C95', 'B100', 'B125']
rows = []
terc = []
for cls in CLASSES:
    m, ks, side = legs(cls)
    y, p0 = legvals(ks, side, P0)
    for f in NEWF:
        _, p1 = legvals(ks, side, P1[f])
        d = (p1[m] - y[m]) ** 2 - (p0[m] - y[m]) ** 2
        z = Z[f].values
        b, se, nn = slope((y - p0)[m], z[m], wkc[m])
        b2, se2, _ = slope((y - p0)[m], z[m], pidc[m])
        bys = []
        for S in TEST:
            ms = m & (tp.s.values == S)
            bs, _, _ = slope((y - p0)[ms], z[ms], wkc[ms])
            bys.append(None if np.isnan(bs) else round(bs, 4))
        rows.append(dict(cls=cls, f=f, n=int(m.sum()), n_feat=nn, hit=y[m].mean(), exp0=p0[m].mean(), dB=d.mean(), dB_se=csum_se(d, wkc[m]),
                         slope=b, se_week=se, z_week=b / se, se_player=se2, z_player=b / se2, by_season=bys))
        tt = T[f].values
        for j in (0, 1, 2):
            mj = m & (tt == j)
            if mj.sum():
                terc.append(dict(cls=cls, f=f, terc=j, n=int(mj.sum()), hit=y[mj].mean(), exp0=p0[mj].mean(), gap0=(y[mj] - p0[mj]).mean()))
ev = pd.DataFrame(rows)
ev.to_csv(OUT + 'eval_followup_player_ms.csv', index=False)
tv = pd.DataFrame(terc)
tv.to_csv(OUT + 'eval_followup_player_ms_terciles.csv', index=False)
print('=== E. multi-season player-level twins (2022-2026 test) ===')
print(ev.round(5).to_string(index=False))
print(tv[tv.cls.isin(['F90', 'F85', 'C90'])].round(4).to_string(index=False))

# ---- 2026 stuff-rate robustness ----
print('=== F. 2026 player stuff-rate robustness ===')
is26 = tp.s.values == 2026
x = tp.pl_stuff.values.astype(float)
rob = []
for cls in ['F90', 'F85', 'F80', 'C90', 'C95']:
    m, ks, side = legs(cls)
    y, p0 = legvals(ks, side, P0)
    mm = m & is26 & ~np.isnan(x)
    z = (x - np.nanmean(x[is26])) / np.nanstd(x[is26])
    b, se, nn = slope((y - p0)[mm], z[mm], wkc[mm])
    b2, se2, _ = slope((y - p0)[mm], z[mm], pidc[mm])
    h1 = mm & (tp.w.values <= 10)
    h2 = mm & (tp.w.values >= 11)
    bh1, sh1, n1 = slope((y - p0)[h1], z[h1], wkc[h1])
    bh2, sh2, n2 = slope((y - p0)[h2], z[h2], wkc[h2])
    # controls: residual on stuff z plus volume, median yards, own ypc, carries share
    ctl = tp[['vol4', 'md8', 'eff', 'sh4']].values[mm]
    ctl = (ctl - ctl.mean(0)) / ctl.std(0)
    Xc = np.c_[np.ones(mm.sum()), z[mm], ctl]
    rr = (y - p0)[mm]
    beta = np.linalg.lstsq(Xc, rr, rcond=None)[0]
    e = rr - Xc @ beta
    XtXi = np.linalg.inv(Xc.T @ Xc)
    meat = np.zeros((Xc.shape[1], Xc.shape[1]))
    for c in np.unique(pidc[mm]):
        gi = pidc[mm] == c
        v = Xc[gi].T @ e[gi]
        meat += np.outer(v, v)
    V = XtXi @ meat @ XtXi
    rec = dict(cls=cls, n=nn, players=int(len(set(pidc[mm]))), weeks=int(len(set(wkc[mm]))), slope=b, z_week=b / se, z_player=b2 / se2,
               slope_w1_10=bh1, n_w1_10=n1, slope_w11_16=bh2, n_w11_16=n2, slope_ctl=beta[1], z_ctl_player=beta[1] / np.sqrt(V[1, 1]))
    for lab, lo, hi in (('lt15', -1, .15), ('15_20', .15, .20), ('ge20', .20, 9)):
        mk = mm & (x >= lo) & (x < hi)
        rec['n_' + lab] = int(mk.sum())
        rec['hit_' + lab] = y[mk].mean() if mk.sum() else np.nan
        rec['exp_' + lab] = p0[mk].mean() if mk.sum() else np.nan
    # expanding-cut veto: flag = stuff rate above the median of all backs' as-of values in earlier weeks
    flag = np.zeros(len(x), bool)
    for w in sorted(set(tp.w.values[is26])):
        prior = x[is26 & (tp.w.values < w) & ~np.isnan(x)]
        if len(prior) >= 40:
            cut = np.quantile(prior, 2 / 3)
            flag |= is26 & (tp.w.values == w) & (x > cut)
    elig = mm & (tp.w.values >= 8)
    rec.update(n_keep=int((elig & ~flag).sum()), hit_keep=y[elig & ~flag].mean(), exp_keep=p0[elig & ~flag].mean(),
               n_veto=int((elig & flag).sum()), hit_veto=y[elig & flag].mean() if (elig & flag).sum() else np.nan,
               exp_veto=p0[elig & flag].mean() if (elig & flag).sum() else np.nan)
    rob.append(rec)
rv = pd.DataFrame(rob)
rv.to_csv(OUT + 'eval_followup_stuff26.csv', index=False)
print(rv.round(4).T.to_string())
# who drives it: F85 legs in the top stuff tercile, by player
m, ks, side = legs('F85')
y, p0 = legvals(ks, side, P0)
mm = m & is26 & ~np.isnan(x)
q2 = np.nanquantile(x[mm], 2 / 3)
top = tp[mm & (x > q2)].assign(y=y[mm & (x > q2)], p0=p0[mm & (x > q2)], k=ks[mm & (x > q2)])
print('F85 top-stuff tercile by player (n legs, hits):')
print(top.groupby('nm').agg(n=('y', 'size'), hits=('y', 'sum'), stuff=('pl_stuff', 'mean'), exp=('p0', 'mean')).sort_values('n', ascending=False).head(25).round(3).to_string())

# ---- real placed Kalshi rushing legs ----
print('=== G. real placed Kalshi rushing legs (research/loss_autopsy/legs_all.jsonl) ===')
rl = []
with open(ROOT + 'research/loss_autopsy/legs_all.jsonl') as fh:
    for line in fh:
        if 'RSHYDS' not in line:
            continue
        d = json.loads(line)
        rl.append(dict(ticker=d.get('ticker'), side=d.get('side'), ask=d.get('ask'), result=d.get('result'), date=d.get('date'),
                       nm=str(d.get('player', '')).split(':')[0].strip(), val=d.get('kalshi_value'), tag=d.get('tag')))
rl = pd.DataFrame(rl)
print('rows', len(rl), 'unique tickers x side', rl.drop_duplicates(['ticker', 'side']).shape[0])
u = rl.drop_duplicates(['ticker', 'side']).copy()
u['rung'] = u.ticker.str.extract(r'-(\d+)$').astype(float)
last = pan[pan.s == 2026].sort_values('w').groupby('nm').tail(1)[['nm', 'w', 'pl_stuff', 'pl_ly', 'po_stuff8', 'pd_stuff8', 'o_grind8']]
u = u.merge(last, on='nm', how='left')
print(u[['date', 'nm', 'side', 'rung', 'ask', 'result', 'val', 'w', 'pl_stuff', 'pl_ly', 'po_stuff8']].round(3).to_string(index=False))
u.to_csv(OUT + 'eval_followup_real_legs.csv', index=False)
print('done')
