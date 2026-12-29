#!/usr/bin/env python3
"""Exp 80 = IDEA-115: paired early-vs-last candle drift on the other 5 college series. DESCRIPTIVE, no prereg. PAPER / READ-ONLY, no network.
Declared before computing:
 - Parquet and candle definitions = Exp 78: research/college_pregame_2026-11-28/kalshi_pregame_prices.parquet.
   t6 = last hourly candle ending <= S-6h; t24 = last ending <= S-24h; open = first post-open candle; last = last ending <= S (candles.py).
 - Confirmation series (the 5): KXNCAAMBGAME, KXNCAAMBSPREAD, KXNCAAFGAME, KXNCAAFSPREAD, KXNCAAFTOTAL.
   KXNCAAMBTOTAL is the Exp 78 DISCOVERY cell, recomputed here with the same code for comparison only; it does not count toward the win rule.
 - Pair = same ticker and side with a valid early horizon AND a valid last row, volume > 0 at BOTH candles, 0 < yes_bid <= yes_ask < 1, result yes/no.
   YES a = yes_ask, NO a = 1 - yes_bid. d = r(early) - r(last), r = (y - a - 0.07a(1-a))*100. Outcomes cancel: d is fee-adjusted price drift.
 - Main band: early-horizon ask >= 0.85 (the Exp 78 discovery band). Also all bands and <0.15 / 0.15-0.50 / 0.50-0.85.
 - CIs: game-clustered (game = event_ticker segment 2) AND day-clustered (PT scheduled-start date), B 2000, seed 115 game / 1151 day, 95%.
 - Win rule (Ideas Bot), applied per horizon to the 0.85+ band: CI upper < 0 in 3+ of the 5 confirmation series. Reported under game clustering, day
   clustering, and both. Multiplicity: 5 series x 3 horizons = 15 main-band tests; NCAAMB TOTAL is not an independent confirmation.
 - Event dates 2026-11-28/29 shown separately, never used. IDEA-56 window (date_min, date_max, n_days, n_games) on every cell; n_days < 14 -> TOO SHORT.
 - Signal vs actual: hit and both asks; beats-the-price r at each horizon is separate from the paired d.
"""
import os, json
import numpy as np, pandas as pd
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.abspath(os.path.join(H, '../..'))
P0 = pd.read_parquet(os.path.join(R, 'research/college_pregame_2026-11-28/kalshi_pregame_prices.parquet'))
P0 = P0[P0.result.isin(['yes', 'no'])]
CONF = ['KXNCAAMBGAME', 'KXNCAAMBSPREAD', 'KXNCAAFGAME', 'KXNCAAFSPREAD', 'KXNCAAFTOTAL']
ALLS = CONF + ['KXNCAAMBTOTAL']; HZ = ('t6', 't24', 'open')
fee = lambda a: 0.07 * a * (1 - a)
band = lambda a: '<0.15' if a < .15 else ('0.15-0.50' if a < .5 else ('0.50-0.85' if a < .85 else '>=0.85'))
def sides(df, hz):
    P = df[(df.horizon == hz) & (df.yes_bid > 0) & (df.yes_ask < 1) & (df.yes_bid <= df.yes_ask) & (df.volume > 0)]
    B = pd.concat([P.assign(side='yes', a=P.yes_ask, y=(P.result == 'yes').astype(float)),
                   P.assign(side='no', a=1 - P.yes_bid, y=(P.result == 'no').astype(float))])
    return B[['ticker', 'event_ticker', 'side', 'a', 'y', 'scheduled_start_utc']]
def boot(x, col, cl, seed):
    g = x.groupby(cl)[col].agg(['sum', 'size']);
    if not len(g): return [None, None], None
    rng = np.random.default_rng(seed); k = rng.integers(0, len(g), (2000, len(g)))
    v = g['sum'].values[k].sum(1) / g['size'].values[k].sum(1); lo, hi = np.percentile(v, [2.5, 97.5])
    return [round(float(lo), 2), round(float(hi), 2)], round(float(hi - lo), 2)
def cell(x, early):
    if not len(x): return dict(n_sides=0)
    cgi, wg = boot(x, 'd', 'game', 115); cdi, wd = boot(x, 'd', 'day', 1151)
    re_g, _ = boot(x, 're', 'game', 115); rl_g, _ = boot(x, 'rl', 'game', 115)
    return dict(n_sides=len(x), n_games=int(x.game.nunique()), n_days=int(x.day.nunique()), date_min=x.day.min(), date_max=x.day.max(),
                TOO_SHORT_IDEA56=bool(x.day.nunique() < 14), hit=round(float(x.y.mean()), 4),
                a_early=round(float(x.ae.mean()), 4), a_last=round(float(x.al.mean()), 4),
                signal_hit_minus_early_pp=round(float((x.y - x.ae).mean() * 100), 2), signal_hit_minus_last_pp=round(float((x.y - x.al).mean() * 100), 2),
                r_early=round(float(x.re.mean()), 2), r_early_ci_game=re_g, r_last=round(float(x.rl.mean()), 2), r_last_ci_game=rl_g,
                paired_d=round(float(x.d.mean()), 2), d_ci_game=cgi, d_ci_game_width=wg, d_ci_day=cdi, d_ci_day_width=wd,
                WIN_game_upper_lt_0=bool(cgi[1] is not None and cgi[1] < 0), WIN_day_upper_lt_0=bool(cdi[1] is not None and cdi[1] < 0),
                WIN_both=bool(cgi[1] is not None and cgi[1] < 0 and cdi[1] is not None and cdi[1] < 0), early_horizon=early)
def cuts(A, early):
    bar = A.day.isin(['2026-11-28', '2026-11-29']); X = A[~bar]
    return dict(all_bands=cell(X, early), main_085plus=cell(X[X.ae >= .85], early),
                by_early_band={b: cell(g, early) for b, g in X.groupby(X.ae.map(band))}, barred_shown_only=cell(A[bar], early))
OUT = {}
for ser in ALLS:
    df = P0[P0.series == ser]; last = sides(df, 'last'); OUT[ser] = {}
    for hz in HZ:
        A = sides(df, hz).merge(last, on=['ticker', 'event_ticker', 'side', 'y', 'scheduled_start_utc'], suffixes=('e', 'l'))
        if not len(A): OUT[ser][hz] = dict(all_bands=dict(n_sides=0)); continue
        A['re'] = (A.y - A.ae - fee(A.ae)) * 100; A['rl'] = (A.y - A.al - fee(A.al)) * 100; A['d'] = A.re - A.rl
        A['game'] = A.event_ticker.map(lambda t: t.split('-')[1])
        A['day'] = pd.to_datetime(A.scheduled_start_utc).dt.tz_convert('America/Los_Angeles').dt.strftime('%Y-%m-%d')
        OUT[ser][hz] = cuts(A, hz)
# win tally (confirmation series only, main 0.85+ band)
def tally(which):
    rows = []
    for ser in CONF:
        for hz in HZ:
            c = OUT[ser][hz].get('main_085plus') or {}
            rows.append(dict(series=ser, horizon=hz, n_sides=c.get('n_sides', 0), n_games=c.get('n_games'), n_days=c.get('n_days'),
                             TOO_SHORT_IDEA56=c.get('TOO_SHORT_IDEA56'), paired_d=c.get('paired_d'), d_ci_game=c.get('d_ci_game'),
                             d_ci_day=c.get('d_ci_day'), win=c.get(which, False)))
    per_hz = {hz: sum(r['win'] for r in rows if r['horizon'] == hz) for hz in HZ}
    return dict(n_tests=15, wins_of_15=sum(r['win'] for r in rows), wins_per_horizon=per_hz,
                rule_3_of_5_met={hz: per_hz[hz] >= 3 for hz in HZ}, cells=rows)
OUT['WIN_TALLY'] = dict(note='KXNCAAMBTOTAL is the discovery cell and is excluded from this tally. 15 tests = 5 series x 3 horizons on the 0.85+ band.',
                        game_clustered=tally('WIN_game_upper_lt_0'), day_clustered=tally('WIN_day_upper_lt_0'), both_clusterings=tally('WIN_both'))
json.dump(OUT, open(os.path.join(H, 'exp80_idea115_results.json'), 'w'), indent=1, default=str)
# compact print
for ser in ALLS:
    tag = 'DISCOVERY' if ser == 'KXNCAAMBTOTAL' else 'confirm'
    for hz in HZ:
        m = OUT[ser][hz].get('main_085plus') or {}; a = OUT[ser][hz].get('all_bands') or {}
        print(tag, ser, hz, '085+', {k: m.get(k) for k in ('n_sides','n_games','n_days','date_min','date_max','TOO_SHORT_IDEA56','paired_d','d_ci_game','d_ci_day','WIN_both')})
        print('   all', {k: a.get(k) for k in ('n_sides','n_games','n_days','paired_d','d_ci_game','d_ci_day','WIN_both')})
print(json.dumps(OUT['WIN_TALLY'], indent=1, default=str))
