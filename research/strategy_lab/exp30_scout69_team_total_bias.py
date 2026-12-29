"""Exp 30 = scout #69 IMPLIED-TEAM-TOTAL-CHARACTERISTIC-BIAS (Dare & Dennis 2011). Cycle 20, Nov 30 2026. PAPER ONLY, no network.
PREREG (written before any error below was computed):
 Implied scores from the close: favorite A, underdog B, CSL = |spread| (points A is favored by), CTL = total.
   E(S_B) = (CTL - CSL)/2 ; E(S_A) = E(S_B) + CSL. error = actual team score - implied (positive = team underestimated).
 Characteristics: F, U, H, A, HF, AU, AF, HU. Pick'em (CSL==0) rows excluded from F/U-based cells; neutral-site games excluded
   from H/A-based cells.
 Data on disk (closes that actually exist):
   NFL: data/raw/nfl_games.csv (nflverse spread_line: + = home favored; total_line), all game types.
        TRAIN seasons 2021-2025. HOLDOUT season 2026 (= 2026-27) only.
   CBB: data/cbb/closing_lines.parquet (explicit_close; one row per game = lowest 'priority' value, ties -> first) joined to
        data/cbb/games.parquet final scores (home_spread: - = home favored). TRAIN seasons 2024-2026 (2023-24..2025-26; no
        2021-23 closes on disk). HOLDOUT season 2027 (= 2026-27) only.
   NBA and CFB: no multi-season closes on disk (game_lines.db NBA = 17 current-season closes; no CFB closes) -> skipped.
 Stats: mean error per cell, 95% CI by game bootstrap (2000 draws, seed 69). Also OLS error ~ implied for AU and HU (Table 2 analog).
 Survives only if TRAIN CI excludes 0 AND HOLDOUT mean has the same sign with its CI excluding 0. If nothing survives, no
 Kalshi team-total step. 1981-2005 signs (all eight positive) are as relayed by the parent from the 2008 working paper, not re-read by me.
"""
import os, json, random
import numpy as np, pandas as pd
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.join(H, '..', '..')
def team_rows(df):
    # df: gid, season, home_sp (home margin expected, + = home favored), tot, hs, as_, neutral
    rows = []
    for r in df.itertuples():
        csl = abs(r.home_sp); eb = (r.tot - csl) / 2; ea = eb + csl
        if r.home_sp > 0: hf = True
        elif r.home_sp < 0: hf = False
        else: hf = None
        for is_home, score in ((True, r.hs), (False, r.as_)):
            fav = None if hf is None else (hf if is_home else not hf)
            imp = (ea if fav else eb) if fav is not None else r.tot / 2
            rows.append(dict(gid=r.gid, season=r.season, home=is_home, fav=fav, neutral=bool(r.neutral), imp=imp, err=score - imp))
    return pd.DataFrame(rows)
CELLS = {'F': lambda d: d[d.fav == True], 'U': lambda d: d[d.fav == False],
         'H': lambda d: d[(~d.neutral) & d.home], 'A': lambda d: d[(~d.neutral) & (~d.home)],
         'HF': lambda d: d[(~d.neutral) & d.home & (d.fav == True)], 'AU': lambda d: d[(~d.neutral) & (~d.home) & (d.fav == False)],
         'AF': lambda d: d[(~d.neutral) & (~d.home) & (d.fav == True)], 'HU': lambda d: d[(~d.neutral) & d.home & (d.fav == False)]}
def boot_mean(x, gid, seed=69, n=2000):
    rng = np.random.default_rng(seed); g = pd.Series(x).groupby(np.asarray(gid)); s = g.sum().values; c = g.size().values; k = len(s); v = []
    for _ in range(n):
        i = rng.integers(0, k, k); v.append(s[i].sum() / c[i].sum())
    return [round(float(np.percentile(v, 2.5)), 3), round(float(np.percentile(v, 97.5)), 3)]
def cells(d):
    o = {}
    for k, f in CELLS.items():
        x = f(d)
        if len(x): o[k] = dict(n=len(x), mean_err=round(x.err.mean(), 3), ci=boot_mean(x.err.values, x.gid.values), mean_implied=round(x.imp.mean(), 2))
    for k in ('AU', 'HU'):
        x = CELLS[k](d)
        if len(x) > 10:
            b, a = np.polyfit(x.imp, x.err, 1); o[k + '_reg'] = dict(intercept=round(float(a), 3), slope=round(float(b), 4), n=len(x))
    return o
OUT = {}
n = pd.read_csv(os.path.join(R, 'data/raw/nfl_games.csv'), low_memory=False)
n = n[n.season.between(2021, 2026) & n.home_score.notna() & n.away_score.notna() & n.spread_line.notna() & n.total_line.notna()]
nf = pd.DataFrame(dict(gid=n.game_id, season=n.season, home_sp=n.spread_line, tot=n.total_line, hs=n.home_score, as_=n.away_score, neutral=n.location == 'Neutral'))
TN = team_rows(nf)
OUT['NFL'] = dict(train_games=int(nf[nf.season <= 2025].shape[0]), holdout_games=int(nf[nf.season == 2026].shape[0]),
                  TRAIN=cells(TN[TN.season <= 2025]), HOLDOUT=cells(TN[TN.season == 2026]))
c = pd.read_parquet(os.path.join(R, 'data/cbb/closing_lines.parquet'))
c = c[c.home_spread.notna() & c.total.notna()].sort_values(['game_id', 'priority']).drop_duplicates('game_id')
g = pd.read_parquet(os.path.join(R, 'data/cbb/games.parquet'))
m = c.merge(g[['game_id', 'final', 'home_score', 'away_score', 'neutral']], on='game_id', how='inner')
m = m[(m.final == True) & m.home_score.notna() & m.away_score.notna()]
cf = pd.DataFrame(dict(gid=m.game_id, season=m.season, home_sp=-m.home_spread, tot=m.total, hs=m.home_score, as_=m.away_score, neutral=m.neutral.fillna(False)))
TC = team_rows(cf)
OUT['CBB'] = dict(train_games=int(cf[cf.season <= 2026].shape[0]), holdout_games=int(cf[cf.season == 2027].shape[0]),
                  TRAIN=cells(TC[TC.season <= 2026]), HOLDOUT=cells(TC[TC.season == 2027]))
surv = {}
for sp in ('NFL', 'CBB'):
    for k in CELLS:
        tr = OUT[sp]['TRAIN'].get(k); ho = OUT[sp]['HOLDOUT'].get(k)
        if not tr or not ho: continue
        ok_tr = tr['ci'][0] > 0 or tr['ci'][1] < 0
        ok_ho = np.sign(ho['mean_err']) == np.sign(tr['mean_err']) and (ho['ci'][0] > 0 or ho['ci'][1] < 0)
        surv[f'{sp}|{k}'] = dict(train_ci_excl0=bool(ok_tr), holdout_same_sign_ci_excl0=bool(ok_ho), survives=bool(ok_tr and ok_ho),
                                 sign_vs_1981_2005_positive=bool(tr['mean_err'] > 0))
OUT['survival'] = surv
OUT['n_survive'] = sum(v['survives'] for v in surv.values())
json.dump(OUT, open(os.path.join(H, 'exp30_scout69_results.json'), 'w'), indent=1, default=str)
for sp in ('NFL', 'CBB'):
    print(sp, OUT[sp]['train_games'], OUT[sp]['holdout_games'])
    for k in list(CELLS) + ['AU_reg', 'HU_reg']:
        print('  ', k, OUT[sp]['TRAIN'].get(k), '|', OUT[sp]['HOLDOUT'].get(k))
print('survive', OUT['n_survive'], [k for k, v in surv.items() if v['survives']])
