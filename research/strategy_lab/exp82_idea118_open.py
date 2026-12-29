#!/usr/bin/env python3
"""Exp 82 = IDEA-118: open-horizon 0.85+ YES vs the opposite NO, fee-adjusted r. DESCRIPTIVE, no prereg. PAPER / READ-ONLY, no network.
Declared before computing:
 - Parquet and open-candle definition = Exp 78/80: research/college_pregame_2026-11-28/kalshi_pregame_prices.parquet,
   horizon 'open' = first post-open hourly candle; volume > 0; 0 < yes_bid <= yes_ask < 1; result yes/no. All 6 series.
 - Cohort = markets with yes_ask >= 0.85 at that open candle. Two sides of the SAME market:
     YES: a = yes_ask, y = 1{result == yes}
     opposite NO: a = 1 - yes_bid, y = 1{result == no}
   r = (y - a - 0.07a(1-a))*100. Signal = (hit - a)*100 pp, reported separately from r.
 - Width = yes_ask - yes_bid (also = YES all-in quote + NO all-in quote - 1, before fees). Mean, median, p25, p75.
 - CIs: game-clustered (game = event_ticker segment 2) AND day-clustered (PT scheduled-start date), B 2000, seed 118 game / 1181 day, 95%.
   Win = opposite-side r CI lower bound > 0, under BOTH clusterings (also reported per clustering). Per series and pooled.
 - Event dates 2026-11-28/29 shown separately, never used. IDEA-56 window on every cell; n_days < 14 -> TOO SHORT.
 - Caveat, stated before looking: open quotes may be stale first prints (Exp 80: NCAAMB GAME open YES ask 0.941 vs last 0.729). Volume > 0
   does not establish that a 0.85+ ask (or the opposite bid) was fillable in size. A statistical win is not a tradable edge without
   executability evidence. If both sides lose, the cell folds into IDEA-64 (never touch the open).
"""
import os, json
import numpy as np, pandas as pd
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.abspath(os.path.join(H, '../..'))
P0 = pd.read_parquet(os.path.join(R, 'research/college_pregame_2026-11-28/kalshi_pregame_prices.parquet'))
fee = lambda a: 0.07 * a * (1 - a)
SERIES = ['KXNCAAMBGAME', 'KXNCAAMBSPREAD', 'KXNCAAMBTOTAL', 'KXNCAAFGAME', 'KXNCAAFSPREAD', 'KXNCAAFTOTAL']
def boot(x, col, cl, seed):
    g = x.groupby(cl)[col].agg(['sum', 'size'])
    if not len(g): return [None, None], None
    rng = np.random.default_rng(seed); k = rng.integers(0, len(g), (2000, len(g)))
    v = g['sum'].values[k].sum(1) / g['size'].values[k].sum(1); lo, hi = np.percentile(v, [2.5, 97.5])
    return [round(float(lo), 2), round(float(hi), 2)], round(float(hi - lo), 2)
def side_cell(x, acol, ycol, rcol):
    if not len(x): return dict(n=0)
    cgi, wg = boot(x, rcol, 'game', 118); cdi, wd = boot(x, rcol, 'day', 1181)
    return dict(n=len(x), n_games=int(x.game.nunique()), n_days=int(x.day.nunique()), date_min=x.day.min(), date_max=x.day.max(),
                TOO_SHORT_IDEA56=bool(x.day.nunique() < 14), hit=round(float(x[ycol].mean()), 4),
                mean_ask=round(float(x[acol].mean()), 4),
                signal_hit_minus_ask_pp=round(float((x[ycol] - x[acol]).mean() * 100), 2),
                r_after_fee=round(float(x[rcol].mean()), 2), r_ci_game=cgi, r_ci_game_width=wg, r_ci_day=cdi, r_ci_day_width=wd,
                WIN_game_lower_gt_0=bool(cgi[0] is not None and cgi[0] > 0),
                WIN_day_lower_gt_0=bool(cdi[0] is not None and cdi[0] > 0),
                WIN_both=bool(cgi[0] is not None and cgi[0] > 0 and cdi[0] is not None and cdi[0] > 0))
def width_stats(w):
    if not len(w): return dict(n=0)
    return dict(n=len(w), mean=round(float(w.mean()), 4), median=round(float(w.median()), 4),
                p25=round(float(w.quantile(0.25)), 4), p75=round(float(w.quantile(0.75)), 4),
                min=round(float(w.min()), 4), max=round(float(w.max()), 4))
def pack(X):
    yes = side_cell(X, 'a_yes', 'y_yes', 'r_yes'); no = side_cell(X, 'a_no', 'y_no', 'r_no')
    both_lose = bool(yes.get('n') and yes['r_ci_game'][1] < 0 and yes['r_ci_day'][1] < 0 and no['r_ci_game'][1] < 0 and no['r_ci_day'][1] < 0)
    return dict(yes_ask_ge_085=yes, opposite_no=no, width=width_stats(X['width']),
                both_sides_lose=both_lose, folds_into_IDEA64_never_touch_open=both_lose,
                WIN_opposite_r_lower_gt_0=no.get('WIN_both', False))
def frame(P):
    A = P[(P.horizon == 'open') & (P.volume > 0) & P.result.isin(['yes', 'no']) & (P.yes_bid > 0) & (P.yes_ask < 1) & (P.yes_bid <= P.yes_ask) & (P.yes_ask >= 0.85)].copy()
    A['a_yes'] = A.yes_ask; A['y_yes'] = (A.result == 'yes').astype(float)
    A['a_no'] = 1 - A.yes_bid; A['y_no'] = (A.result == 'no').astype(float)
    A['r_yes'] = (A.y_yes - A.a_yes - fee(A.a_yes)) * 100; A['r_no'] = (A.y_no - A.a_no - fee(A.a_no)) * 100
    A['width'] = A.yes_ask - A.yes_bid
    A['game'] = A.event_ticker.map(lambda t: t.split('-')[1] if t.count('-') else t)
    A['day'] = pd.to_datetime(A.scheduled_start_utc).dt.tz_convert('America/Los_Angeles').dt.strftime('%Y-%m-%d')
    return A
P = P0[P0.series.isin(SERIES)]
OUT = dict(caveat='Open quotes may be stale first prints (Exp 80: NCAAMB GAME open YES ask 0.941 vs last 0.729). Volume>0 does not establish fillability in size; a statistical win is not a tradable edge without executability evidence.',
           per_series={}, pooled=None)
Aall = frame(P)
bar = Aall.day.isin(['2026-11-28', '2026-11-29'])
OUT['pooled'] = pack(Aall[~bar]); OUT['pooled_barred_shown_only'] = pack(Aall[bar])
for s in SERIES:
    B = Aall[Aall.series == s]
    OUT['per_series'][s] = dict(excl_barred=pack(B[~bar.loc[B.index]]), barred_shown_only=pack(B[bar.loc[B.index]]))
json.dump(OUT, open(os.path.join(H, 'exp82_idea118_results.json'), 'w'), indent=1, default=str)
def brief(p):
    y, n, w = p['yes_ask_ge_085'], p['opposite_no'], p['width']
    return dict(yes= {k: y.get(k) for k in ('n','n_games','n_days','date_min','date_max','TOO_SHORT_IDEA56','hit','mean_ask','signal_hit_minus_ask_pp','r_after_fee','r_ci_game','r_ci_day','WIN_both')},
                no= {k: n.get(k) for k in ('n','hit','mean_ask','signal_hit_minus_ask_pp','r_after_fee','r_ci_game','r_ci_day','WIN_both')},
                width=w, both_lose=p['both_sides_lose'], win_opposite=p['WIN_opposite_r_lower_gt_0'])
print('POOLED', json.dumps(brief(OUT['pooled']), indent=1))
print('BARRED', json.dumps(brief(OUT['pooled_barred_shown_only']), indent=1))
for s, v in OUT['per_series'].items():
    print(s, json.dumps(brief(v['excl_barred'])))
