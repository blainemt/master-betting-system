#!/usr/bin/env python3
"""Exp 34 = Cycle 21 parent-verify (Nov 30 2026). PAPER ONLY, no network, read-only on data.
(a) Exp 32 recomputed under the STANDING split (TRAIN seasons <= 2026, HOLDOUT = season 2027 only) by executing the committed
    exp32 source with only the split line and output path changed. As-run numbers are kept in exp32_scout73_results.json.
(b) Holdout windows (date_min, date_max, n_days, n_games) for Exp 32 as-run, Exp 32 standing, Exp 30 CBB HO, Exp 33 as-run HO.
    IDEA-56 rule adopted: n_days < 14 -> TOO SHORT (neither confirmed nor refuted).
(c) Sign-convention checks: corr(closing_lines.home_spread, home margin); corr(nfl spread_line, result).
(d) Exp 33 recomputed with TRAIN/descriptive = seasons 2021-2026 (2026 = completed weeks only; no week >= 15 yet), as-run HO block
    kept only for comparison. There is NO 2026-27 late-season holdout yet.
"""
import os, json, numpy as np, pandas as pd
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.abspath(os.path.join(H, '../..'))
OUT = {}
def win(dates, n=None):
    d = pd.to_datetime(pd.Series(dates)).dt.date
    nd = int(d.nunique()); return dict(date_min=str(d.min()), date_max=str(d.max()), n_days=nd, n_games=int(len(d) if n is None else n),
                                       flag='TOO SHORT (n_days<14)' if nd < 14 else 'ok')
# (a) Exp 32 standing split
src = open(os.path.join(H, 'exp32_scout73_cbb_info_variance.py')).read()
a = "TR, HO = m[m.season <= 2025].copy(), m[m.season >= 2026].copy()"; assert src.count(a) == 1
src = src.replace(a, "TR, HO = m[m.season <= 2026].copy(), m[m.season == 2027].copy()")
b = "open(os.path.join(H, 'exp32_scout73_results.json'), 'w')"; assert src.count(b) == 1
src = src.replace(b, "open(os.path.join(H, '_exp34_tmp_exp32_standing.json'), 'w')").replace('print(json.dumps(OUT, indent=1, default=str))', '')
ns = {'__file__': os.path.join(H, 'exp32_scout73_cbb_info_variance.py'), '__name__': 'x'}; exec(compile(src, 'exp32_standing', 'exec'), ns)
tmp = os.path.join(H, '_exp34_tmp_exp32_standing.json'); OUT['exp32_standing'] = json.load(open(tmp)); os.remove(tmp)
m = ns['m']
OUT['windows'] = dict(exp32_asrun_HO=win(m[m.season >= 2026].game_day), exp32_asrun_HO_season2026=win(m[m.season == 2026].game_day),
                      exp32_standing_HO=win(m[m.season == 2027].game_day), exp32_standing_TRAIN=win(m[m.season <= 2026].game_day))
OUT['cbb_corr_home_spread_vs_margin'] = round(float(np.corrcoef(m.home_spread, m.margin)[0, 1]), 3)
OUT['cbb_corr_mu_vs_margin'] = round(float(np.corrcoef(m.mu, m.margin)[0, 1]), 3)
# Exp 30 CBB holdout (same join as exp30: lowest priority, needs spread and total)
c = pd.read_parquet(os.path.join(R, 'data/cbb/closing_lines.parquet')); g = pd.read_parquet(os.path.join(R, 'data/cbb/games.parquet'))
c30 = c[c.home_spread.notna() & c.total.notna()].sort_values(['game_id', 'priority']).drop_duplicates('game_id')
j = c30.merge(g[['game_id', 'final', 'home_score', 'away_score', 'game_day']], on='game_id')
j = j[(j.final == True) & j.home_score.notna() & (j.season == 2027)]
OUT['windows']['exp30_cbb_HO'] = win(j.game_day)
OUT['windows']['exp30_cbb_HO']['books'] = j.book.value_counts().to_dict()
OUT['windows']['exp30_cbb_HO']['fetched_at'] = [str(j.fetched_at.min()), str(j.fetched_at.max())]
s27 = g[g.season == 2027]; f27 = s27[s27.final == True]
OUT['games_parquet_2027'] = dict(n=len(s27), final=len(f27), last_final_game_day=str(f27.game_day.max()), last_final_start_utc=str(f27.start_utc.max()))
# (c)/(d) NFL
n = pd.read_csv(os.path.join(R, 'data/raw/nfl_games.csv'), low_memory=False)
k = n[n.result.notna() & n.spread_line.notna()]
OUT['nfl_corr_spread_line_vs_result'] = round(float(np.corrcoef(k.spread_line, k.result)[0, 1]), 3)
OUT['nfl_2026_completed'] = dict(max_week=int(k[k.season == 2026].week.max()), n=int((k.season == 2026).sum()), last_day=str(k[k.season == 2026].gameday.max()))
src = open(os.path.join(H, 'exp33_scout75_nfl_late_away_fav.py')).read()
a = "TR, HO = n[n.season.between(2021, 2024)], n[n.season == 2025]"; assert src.count(a) == 1
src = src.replace(a, "TR, HO = n[n.season.between(2021, 2026)], n[n.season == 2025]")
b = "open(os.path.join(H, 'exp33_scout75_results.json'), 'w')"; assert src.count(b) == 1
src = src.replace(b, "open(os.path.join(H, '_exp34_tmp_exp33.json'), 'w')").replace('print(json.dumps(OUT, indent=1, default=str))', '')
ns = {'__file__': os.path.join(H, 'exp33_scout75_nfl_late_away_fav.py'), '__name__': 'x'}; exec(compile(src, 'exp33_2021_2026', 'exec'), ns)
tmp = os.path.join(H, '_exp34_tmp_exp33.json'); r33 = json.load(open(tmp)); os.remove(tmp)
OUT['exp33_train_2021_2026'] = dict(TRAIN=r33['TRAIN'], TRAIN_by_season=r33['TRAIN_by_season'], train_seasons_D_negative=r33['train_seasons_D_negative'],
                                    note='2026 contributes EARLY games only (no week>=15 yet); HOLDOUT block omitted, no 2026-27 late HO exists')
nn = ns['n']; ho = nn[nn.season == 2025]
OUT['windows']['exp33_asrun_HO_all2025'] = win(ho.gameday)
OUT['windows']['exp33_asrun_HO_AF_LATE'] = win(ho[ho.af & ho.late].gameday)
json.dump(OUT, open(os.path.join(H, 'exp34_cycle21_verify_results.json'), 'w'), indent=1, default=str)
print(json.dumps({k: v for k, v in OUT.items() if k not in ('exp32_standing',)}, indent=1, default=str))
s = OUT['exp32_standing']; print(json.dumps({k: s[k] for k in ('n_train', 'n_holdout', 'holdout_by_season', 'PASS', 'M2_logdens_gain', 'M3_favwin_ll_gain', 'market_heavyfav_holdout')}, default=str))
print(json.dumps({k: s[k]['ratio_LOW_over_HIGH'] for k in ('M1_TRAIN', 'M1_HOLDOUT')}))
