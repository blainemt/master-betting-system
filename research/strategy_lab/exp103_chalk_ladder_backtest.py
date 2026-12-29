#!/usr/bin/env python3
"""Exp 103: do 25-40 legs of 0.90+ asks beat the QUOTED price?  Bet Placer's RFQ ladder (market_scout/RFQ_LADDER_2026-12-01.csv, commit 33bedf01f).  PAPER / READ-ONLY, EXPLORATORY.
EV per $1 on a ticket = H_true / allin, H_true = L * P0 (P0 = product of leg asks, L = joint lift over it) => EV = L * phi, phi = P0 / combo_allin (quote factor, from the CSV).
Part 1 verifies the CSV ratios.  Part 2 backtests L on settled 0.90-0.99 legs: NBA/NHL props (exp43 S-2h snapshot), NCAAB game/spread/total (exp95 t-6h snapshot, /tmp/lpe_cbb_sides.parquet), CFB (football PROXY for NFL, NOT NFL).
NFL game lines: no settled priced 0.90+ legs on disk (k_legs NFL = 90 props at ask exactly .90) -> not backtestable here.  Windows: Nov 6-27 primary; Nov 28-29 barred (shown apart); Nov 30 one look (NBA/NHL only).
Ticket draws: per night, R random tickets; one-per-game or same-game-allowed (<=5 legs/game, distinct market/player).  L = sum(all-hit)/sum(P0); night-clustered bootstrap B=2000 (nights resampled, each night's ticket set kept whole)."""
import os, sys, json, math, numpy as np, pandas as pd
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); import lpe2_load; from lpe_common import holdout_line
R = os.path.abspath(os.path.join(H, '..')); OUT = {}
# ---------- Part 1: verify the CSV ----------
d = pd.read_csv(os.path.join(R, 'market_scout/RFQ_LADDER_2026-12-01.csv')); d = d.dropna(subset=['quote_multiple']).copy()
d['phi'] = d.product_leg_asks / d.combo_allin_price_per_contract       # ask-product / combo all-in (fee charged ONCE per combo)
d['net_csv_check'] = d.product_leg_asks_after_leg_fee / d.combo_allin_price_per_contract
hi = d[d.leg_ask_min >= 0.89]
def q(x): return [round(float(v), 3) for v in np.percentile(x, [0, 50, 100])]
ver = {}
for n, g in hi.groupby('n_legs'):
    ver[int(n)] = dict(n_rfq=len(g), n_quotes_median=float(g.n_quotes.median()), quote_multiple_min_med_max=q(g.quote_multiple), csv_raw_ratio_min_med_max=q(g.ratio_quote_over_product_raw), csv_net_ratio_min_med_max=q(g.ratio_quote_over_product_net_of_fees),
                       phi_ask_product_over_combo_allin_min_med_max=q(g.phi), per_leg_fee_inflation_factor_median=round(float((g.product_leg_asks_after_leg_fee / g.product_leg_asks).median()), 3), csv_net_equals_afterfee_product_over_allin_maxdiff=round(float((g.net_csv_check - g.ratio_quote_over_product_net_of_fees).abs().max()), 4),
                       leg_ask_median_of_medians=round(float(g.leg_ask_median.median()), 3))
OUT['PART1_csv_verification'] = dict(rows_total=int(len(pd.read_csv(os.path.join(R, 'market_scout/RFQ_LADDER_2026-12-01.csv')))), rows_with_quote=int(len(d)), rows_090plus_legs=int(len(hi)), by_n_legs=ver, quote_ts='2026-12-01 ~8:02-8:10 PM PT, 1 evening, NFL markets Dec 3/6/7 only (IDEA-56: n_days=1, TOO SHORT)',
    note='CSV net ratio = (ask product with a per-LEG fee on every leg) / combo all-in. A combo is charged ONE fee on the combo price, so the comparison that matters for EV is phi = ask_product / combo_all_in (no per-leg fee compounding).')
PHI = {int(n): float(g.phi.median()) for n, g in hi.groupby('n_legs')}
PHI_RANGE = {int(n): (float(g.phi.min()), float(g.phi.max())) for n, g in hi.groupby('n_legs')}
# ---------- Part 2: leg pool ----------
E = lpe2_load.load(); E = E[(E.a >= 0.90) & (E.a <= 0.99) & E.binary]
pool = [pd.DataFrame(dict(sport=E.lg.str.upper(), day=E.day, game=E.gm, key=E.player + '|' + E.series + '|' + E.side, a=E.a, y=E.y.astype(float)))]  # one side per player-series enforced by key prefix below
pool[0]['mk'] = (E.player + '|' + E.series).values
C = pd.read_parquet('/tmp/lpe_cbb_sides.parquet'); C = C[(C.horizon == 't6') & (C.a >= 0.90) & (C.a <= 0.99)]
cb = C[C.mkt.str.startswith('CBB') & (C.win.isin(['holdout_cbb_2026_27', 'barred_nov28']))]
cf = C[C.mkt.str.startswith('CFB')]
pool.append(pd.DataFrame(dict(sport='CBB', day=cb.start.values, game='CBB:' + cb.game_id.astype(str).values, key=cb.ticker.values + '|' + cb.side.values, a=cb.a.values, y=cb.y.astype(float).values, mk=cb.ticker.values)))
pool.append(pd.DataFrame(dict(sport='CFB_proxy', day=cf.start.values, game='CFB:' + cf.game_id.astype(str).values, key=cf.ticker.values + '|' + cf.side.values, a=cf.a.values, y=cf.y.astype(float).values, mk=cf.ticker.values)))
P = pd.concat(pool, ignore_index=True); P['y'] = P.y.clip(0, 1)
def window(day): return 'barred_nov28_29' if day in ('2026-11-28', '2026-11-29') else 'one_look_nov30' if day == '2026-11-30' else 'primary_nov06_27' if '2026-11-06' <= day <= '2026-11-27' else 'other'
P['win'] = P.day.map(window)
rng = np.random.default_rng(103)
def hstat(sub, B=2000):
    g = sub.groupby('game').agg(y=('y', 'sum'), a=('a', 'sum')); Y, A = g.y.values, g.a.values; idx = rng.integers(0, len(g), (B, len(g))); hb = Y[idx].sum(1) / A[idx].sum(1)
    h = Y.sum() / A.sum(); return dict(n_legs=int(len(sub)), n_games=int(len(g)), n_days=int(sub.day.nunique()), date_min=sub.day.min(), date_max=sub.day.max(), mean_ask=round(float(sub.a.mean()), 4), hit=round(float(sub.y.mean()), 4), h=round(float(h), 4), h_ci95=[round(float(np.percentile(hb, 2.5)), 4), round(float(np.percentile(hb, 97.5)), 4)], _h=float(h), _lo=float(np.percentile(hb, 2.5)), _hi=float(np.percentile(hb, 97.5)))
def required_h(n, phi): return phi ** (-1 / n)
SPORTS = {'NBA': ['NBA'], 'NHL': ['NHL'], 'NBA+NHL props': ['NBA', 'NHL'], 'CBB': ['CBB'], 'CFB_proxy': ['CFB_proxy'], 'ALL (NBA+NHL+CBB)': ['NBA', 'NHL', 'CBB']}
# leg-level h by sport and window (direct test: is the per-leg haircut mild enough to reach EV 1?)
LEG = {}
for sn, sps in SPORTS.items():
    for w in ('primary_nov06_27', 'barred_nov28_29', 'one_look_nov30'):
        sub = P[P.sport.isin(sps) & (P.win == w)]
        if len(sub) < 100: continue
        r = hstat(sub, B=1000 if w != 'primary_nov06_27' else 2000)
        r.update(h_star_n25=round(required_h(25, PHI[25]), 4), h_star_n40=round(required_h(40, PHI[40]), 4), h_upper_reaches_h_star_n40=bool(r['_hi'] >= required_h(40, PHI[40])), h_upper_reaches_h_star_n25=bool(r['_hi'] >= required_h(25, PHI[25])), too_short=bool(r['n_days'] < 14))
        for k in [k for k in r if k.startswith('_')]: del r[k]
        LEG[f'{sn}|{w}'] = r
CF = P[(P.sport == 'CFB_proxy') & (P.day >= '2026-08-27') & (P.day <= '2026-11-27')]
r = hstat(CF); r.update(too_short=bool(r['n_days'] < 14), note='season window (football proxy for NFL)'); [r.pop(k) for k in [k for k in r if k.startswith('_')]]; LEG['CFB_proxy|season_aug27_nov27'] = r
OUT['PART2_leg_level_h'] = LEG
# ---------- ticket construction ----------
def draw(df, n, mode, R_, cap=5):
    """df: legs of ONE night.  returns list of (allhit, P0)."""
    res = []; idx = np.arange(len(df)); a = df.a.values; y = df.y.values; gm = df.game.values; mk = df.mk.values
    for _ in range(R_):
        order = rng.permutation(idx); gcount = {}; used = set(); sel = []
        for i in order:
            g = gm[i]
            if mk[i] in used: continue
            c = gcount.get(g, 0)
            if mode == 'one_per_game' and c >= 1: continue
            if mode == 'same_game' and c >= cap: continue
            gcount[g] = c + 1; used.add(mk[i]); sel.append(i)
            if len(sel) == n: break
        if len(sel) < n: return res
        res.append((float(np.all(y[sel] == 1)), float(np.prod(a[sel]))))
    return res
TK = {}
def cell_tickets(sps, n, mode, win_filter, R_=300):
    rows = {}
    for day, g in P[P.sport.isin(sps) & (P.win == win_filter)].groupby('day'):
        if mode == 'one_per_game' and g.game.nunique() < n: continue
        if mode == 'same_game' and len(g) < n: continue
        t = draw(g, n, mode, R_)
        if t: rows[day] = (np.array(t), g.game.nunique())
    return rows
def summarize(rows, n, label, hpool):
    if len(rows) < 3: return dict(label=label, n_nights=len(rows), skipped='fewer than 3 nights feasible')
    days = sorted(rows); AH = np.array([rows[d][0][:, 0].sum() for d in days]); P0 = np.array([rows[d][0][:, 1].sum() for d in days]); NT = np.array([len(rows[d][0]) for d in days])
    L = AH.sum() / P0.sum(); idx = rng.integers(0, len(days), (2000, len(days))); Lb = AH[idx].sum(1) / P0[idx].sum(1)
    lo, hi_ = np.percentile(Lb, [2.5, 97.5]); phi = PHI[n]; ph_lo, ph_hi = PHI_RANGE[n]
    hit = AH.sum() / NT.sum(); p0 = P0.sum() / NT.sum()
    return dict(label=label, n_legs=n, n_nights=len(days), tickets=int(NT.sum()), date_min=days[0], date_max=days[-1], too_short=bool(len(days) < 14), mean_P0=round(float(p0), 4), realized_hit_rate=round(float(hit), 4), L_hit_over_askproduct=round(float(L), 3), L_ci95_night_cluster=[round(float(lo), 3), round(float(hi_), 3)],
                L_over_calibrated_indep=round(float(L / hpool ** n), 3), L_cal_ci95=[round(float(lo / hpool ** n), 3), round(float(hi_ / hpool ** n), 3)], h_pool=round(hpool, 4),
                implied_per_leg_h=round(float(L ** (1 / n)), 4), phi_from_csv_median=round(phi, 3), phi_range=[round(ph_lo, 3), round(ph_hi, 3)],
                EV_per_dollar=round(float(L * phi), 3), EV_ci95=[round(float(lo * phi), 3), round(float(hi_ * phi), 3)], EV_ci95_incl_phi_range=[round(float(lo * ph_lo), 3), round(float(hi_ * ph_hi), 3)],
                EV_if_csv_net_ratio_used=round(float(L * float(hi[hi.n_legs == n].ratio_quote_over_product_net_of_fees.median())), 3),
                reference_h_09841_L=round(0.9841 ** n, 3))
for sn in ('NBA+NHL props', 'CBB', 'CFB_proxy', 'ALL (NBA+NHL+CBB)'):
    sps = SPORTS[sn]
    for mode in ('one_per_game', 'same_game'):
        for n in (25, 40):
            for w in ('primary_nov06_27', 'barred_nov28_29'):
                sub = P[P.sport.isin(sps) & (P.win == w)]
                if len(sub) < 100: continue
                hp = float(sub.y.sum() / sub.a.sum())
                if sn == 'CFB_proxy' and w == 'primary_nov06_27':
                    # football proxy: Nov 6-27 only has 3-4 Saturdays; use the season window and label it
                    rows = {}
                    P2 = P[(P.sport == 'CFB_proxy') & (P.day >= '2026-08-27') & (P.day <= '2026-11-27')]
                    for day, g in P2.groupby('day'):
                        if (mode == 'one_per_game' and g.game.nunique() < n) or (mode == 'same_game' and len(g) < n): continue
                        t = draw(g, n, mode, 300)
                        if t: rows[day] = (np.array(t), g.game.nunique())
                    TK[f'{sn}|{mode}|n{n}|season_aug27_nov27(proxy)'] = summarize(rows, n, 'CFB proxy, season window', float(P2.y.sum() / P2.a.sum())); continue
                rows = cell_tickets(sps, n, mode, w)
                TK[f'{sn}|{mode}|n{n}|{w}'] = summarize(rows, n, f'{sn} {mode} n={n} {w}', hp)
OUT['PART2_tickets'] = TK
# ---------- sample size ----------
M40 = PHI[40]; allin40 = float(hi[hi.n_legs == 40].combo_allin_price_per_contract.median()); P040 = float(hi[hi.n_legs == 40].product_leg_asks.median())
def tickets_needed(p1, p0, alpha=0.05, power=0.8):
    from statistics import NormalDist
    z = NormalDist().inv_cdf; return (z(1 - alpha) + z(power)) ** 2 * (p1 * (1 - p1) + p0 * (1 - p0)) / (p1 - p0) ** 2
H1 = allin40; H06 = 0.6 * allin40; H_ref = P040 * 0.9841 ** 40
SS = dict(n_legs=40, median_allin_price=round(allin40, 4), median_ask_product=round(P040, 4), H_for_EV_1=round(H1, 4), H_for_EV_0_6=round(H06, 4), H_if_h_09841=round(H_ref, 4), EV_if_h_09841_phi_median=round(H_ref / allin40, 3),
          tickets_one_sided5pct_power80_EV1_vs_EV0_6=int(math.ceil(tickets_needed(H1, H06))), tickets_EV1_vs_h_09841=int(math.ceil(tickets_needed(H1, H_ref))))
SS['note_nights'] = 'tickets sharing a night share legs (misses correlate through game/night), so nights needed >= tickets / (disjoint 40-leg tickets per night). On CBB nights with >= 60 games that is 1-2 disjoint tickets per night.'
# leg-level: how many 0.90+ legs to separate h=h* from h=0.9841 (miss rate difference), with game design effect from the pool
sub = P[P.sport.isin(['NBA', 'NHL', 'CBB']) & (P.win == 'primary_nov06_27')]; mrate = float(1 - sub.y.mean()); hs = required_h(40, M40)
p_a = 1 - hs * float(sub.a.mean()); p_b = 1 - 0.9841 * float(sub.a.mean())
SS['legs_needed_to_separate_h_star_from_0.9841'] = int(math.ceil(tickets_needed(p_a, p_b)))
SS['legs_available_primary_NBA_NHL_CBB_090plus'] = int(len(sub)); SS['games_available'] = int(sub.game.nunique())
OUT['PART2_sample_size'] = SS
json.dump(OUT, open(os.path.join(H, 'exp103_chalk_ladder_results.json'), 'w'), indent=1)
print(json.dumps(OUT['PART1_csv_verification'], indent=0)[:3500]); print(json.dumps(SS, indent=0))
for k, v in LEG.items(): print('LEG', k, json.dumps(v))
for k, v in TK.items(): print('TK', k, json.dumps(v))
