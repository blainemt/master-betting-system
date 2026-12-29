#!/usr/bin/env python3
"""Exp 33 = scout-2026-11-30-75 NFL LATE-SEASON AWAY FAVOURITES (Borghesi 2007/2012). Cycle 21, Nov 30 2026. PAPER ONLY, no network.
PREREG (written before any number below was computed):
 Data: data/raw/nfl_games.csv (nflverse). spread_line + = home favored (Cycle 20 parent verify: corr +0.43 with home margin).
   result = home - away. Away favourite (AF) = spread_line < 0; home favourite (HF) = spread_line > 0; pick'em and location == 'Neutral' excluded.
   LATE = (game_type == 'REG' and week >= 15) or game_type != 'REG' (playoffs). EARLY = REG weeks 1-14.
   ATS residual from the favourite's side: e = (fav margin) - |spread_line|. Negative = favourite underperformed the close.
   No-vig ML prob of the favourite = proportional devig of home_moneyline / away_moneyline.
 Primary statistic D = mean e(AF, LATE) - mean e(AF, EARLY).  Hypothesis: D < 0.
 Split: TRAIN seasons 2021-2024 (scout's spec), HOLDOUT season 2025 (complete incl. playoffs). 2026 has no week 15+ yet.
 CI: season-week cluster bootstrap, B=2000, seed 75.
 KILL if D sign is negative in fewer than 3 of 4 TRAIN seasons.
 PASS = TRAIN D < 0 with CI < 0, sign negative in >= 3/4 TRAIN seasons, HOLDOUT D < 0 AND HOLDOUT AF-LATE ATS cover rate < 0.50.
 Secondary: AF-LATE hit - no-vig ML (pts); DiD = D_AF - D_HF (late-season effect specific to away favs, not all favs).
 Descriptive (not a test): eras 1999-2008 (overlaps Borghesi samples) and 2009-2020 (post-publication).
 Kalshi: no Kalshi NFL week 15+ game-line history on disk (game_lines.db has current season only). FORWARD PREREG, frozen here:
   2026 REG weeks 15-18 + 2026-27 playoffs, AF game-winner legs, score hit - Kalshi YES ask at the last capture before kickoff,
   game-clustered; claim only if hit - ask < 0 with CI < 0. n will be ~30-45, so expect it to be inconclusive.
"""
import os, json, numpy as np, pandas as pd
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.abspath(os.path.join(H, '../..'))
n = pd.read_csv(os.path.join(R, 'data/raw/nfl_games.csv'), low_memory=False)
n = n[n.result.notna() & n.spread_line.notna() & (n.spread_line != 0) & (n.location != 'Neutral')].copy()
n['late'] = ((n.game_type == 'REG') & (n.week >= 15)) | (n.game_type != 'REG')
n['af'] = n.spread_line < 0; n['csl'] = n.spread_line.abs()
n['favm'] = np.where(n.af, -n.result, n.result); n['e'] = n.favm - n.csl
n['cover'] = np.where(n.e > 0, 1.0, np.where(n.e < 0, 0.0, np.nan)); n['win'] = np.where(n.favm > 0, 1.0, np.where(n.favm < 0, 0.0, np.nan))
def imp(a): a = np.asarray(a, float); return np.where(a < 0, -a / (-a + 100), 100 / (a + 100))
ph, pa = imp(n.home_moneyline), imp(n.away_moneyline); n['pfav'] = np.where(n.af, pa, ph) / (ph + pa)
n['cl'] = n.season.astype(str) + '-' + n.week.astype(str)
def boot_diff(D, col, g1, g2, B=2000, seed=75):
    D = D[D[col].notna()]; cls = D.cl.unique(); grp = {c: x for c, x in D.groupby('cl')}; r = np.random.default_rng(seed); o = []
    for _ in range(B):
        s = pd.concat([grp[c] for c in r.choice(cls, len(cls))]); a = s[g1(s)][col]; b = s[g2(s)][col]
        if len(a) and len(b): o.append(a.mean() - b.mean())
    o = np.sort(o); return [round(float(o[int(.025 * len(o))]), 3), round(float(o[int(.975 * len(o)) - 1]), 3)]
def boot_mean(x, cl, B=2000, seed=75):
    df = pd.DataFrame(dict(v=x, c=cl)).dropna().groupby('c').v.agg(['sum', 'count']); S, N = df['sum'].values, df['count'].values; r = np.random.default_rng(seed)
    o = np.sort([(lambda i: S[i].sum() / N[i].sum())(r.integers(0, len(S), len(S))) for _ in range(B)]); return [round(float(o[50]), 4), round(float(o[1949]), 4)]
AFL = lambda s: s.af & s.late; AFE = lambda s: s.af & ~s.late; HFL = lambda s: ~s.af & s.late; HFE = lambda s: ~s.af & ~s.late
def block(D):
    o = {}
    for nm, f in (('AF_LATE', AFL), ('AF_EARLY', AFE), ('HF_LATE', HFL), ('HF_EARLY', HFE)):
        x = D[f(D)]; o[nm] = dict(n=len(x), mean_e=round(float(x.e.mean()), 3), cover=round(float(x.cover.mean()), 4), cover_n=int(x.cover.notna().sum()),
                                  win_minus_novig_pts=round(float((x.win - x.pfav).mean() * 100), 2) if x.pfav.notna().any() else None)
    o['D_AF'] = round(o['AF_LATE']['mean_e'] - o['AF_EARLY']['mean_e'], 3); o['D_AF_ci'] = boot_diff(D, 'e', AFL, AFE)
    o['D_HF'] = round(o['HF_LATE']['mean_e'] - o['HF_EARLY']['mean_e'], 3)
    o['DiD_AF_minus_HF'] = round(o['D_AF'] - o['D_HF'], 3)
    x = D[AFL(D)]; o['AF_LATE_e_ci'] = boot_mean(x.e.values, x.cl.values); o['AF_LATE_cover_ci'] = boot_mean(x.cover.values, x.cl.values)
    xm = x[x.pfav.notna()]; o['AF_LATE_win_minus_novig_ci_pts'] = [v * 100 for v in boot_mean((xm.win - xm.pfav).values, xm.cl.values)] if len(xm) > 5 else None
    return o
TR, HO = n[n.season.between(2021, 2024)], n[n.season == 2025]
OUT = dict(TRAIN=block(TR), HOLDOUT=block(HO))
OUT['TRAIN_by_season'] = {int(s): dict(n_AF_LATE=int(AFL(x).sum()), D_AF=round(float(x[AFL(x)].e.mean() - x[AFE(x)].e.mean()), 3),
                                       AF_LATE_cover=round(float(x[AFL(x)].cover.mean()), 4)) for s, x in TR.groupby('season')}
neg = sum(v['D_AF'] < 0 for v in OUT['TRAIN_by_season'].values()); OUT['train_seasons_D_negative'] = int(neg); OUT['KILL'] = bool(neg < 3)
OUT['PASS'] = bool(not OUT['KILL'] and OUT['TRAIN']['D_AF_ci'][1] < 0 and OUT['HOLDOUT']['D_AF'] < 0 and OUT['HOLDOUT']['AF_LATE']['cover'] < .5)
OUT['DESCRIPTIVE_eras'] = {lab: block(n[n.season.between(a, b)]) for lab, (a, b) in {'1999-2008': (1999, 2008), '2009-2020': (2009, 2020)}.items()}
json.dump(OUT, open(os.path.join(H, 'exp33_scout75_results.json'), 'w'), indent=1, default=str)
print(json.dumps(OUT, indent=1, default=str))
