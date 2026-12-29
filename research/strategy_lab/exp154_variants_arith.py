#!/usr/bin/env python3
"""Exp 154 variants through the Exp 153 rung arithmetic. PAPER / READ-ONLY / OFFLINE (reads exp153_rungs_h2h_results.json, exp153_idea185_results.json, exp153_maker_sameplayer_rfq_results.json, k_legs via the Exp 144 loader).
V-203a: YES same-player pairs WITHOUT PTS+3PT (lift 1.048 [1.021, 1.075], Exp 153 pairtype) applied to the Exp 153 'cheap, no floor' construction: EV_gross = EV x L^floor(n/2);
   EV_net = EV_gross x exp(-0.436 x paired_share) (RFQ same-player share coefficient, day-boot CI [-.844, +.348], barred-day quotes, weak); paired_share = 2*floor(n/2)/n.
   The cheap pool is asks .50-.60 both sides; the 1.048 lift was measured on YES .55-.75 pairs: the transfer is an assumption.
IDEA-210 (paper-only cheap-anchor arm): chalk base (80% floor chalk pool, h and geo ask from Exp 153 head_to_head['80']['chalk']) + j = 1,2,3 anchor legs from k_legs NBA+NHL, Nov 6-27,
   ask .50-.65 and calibrated p >= ask + .05 (Exp 144 cal). n_chalk = max(0, ceil((ln P - j ln(1/a_c)) / ln(1/a_chalk))); EV = PCT_piecewise(P) x h_c^j x h_chalk^n_chalk.
   h_c = sum(y)/sum(ask) ex-fee, game-clustered bootstrap B=2000 seed 2101; PCT CI approximated log-normal from the Exp 153 piecewise CI. Each cell counted in m."""
import os, json, math, collections
import numpy as np
H = os.path.dirname(os.path.abspath(__file__)); rng = np.random.default_rng(2101); B = 2000
J = json.load(open(os.path.join(H, 'exp153_rungs_h2h_results.json'))); RU = J['fill_curve']['rungs']; HH = J['head_to_head']
RUNGS = ['50', '100', '250', '500', '750', '1000']; OUT = collections.OrderedDict(); cells = 0
# ---- V-203a
L = dict(pt=1.048, lo=1.021, hi=1.075); cheap = HH['none']['cheap']['rungs']; v = {}
for r in RUNGS:
    c = cheap[r]; n = c['legs']; k = n // 2; share = 2 * k / n
    row = dict(posted=c['posted'], legs=n, pairs=k, EV_base=c['EV'], EV_base_ci=c['EV_ci'])
    for nm, l in L.items(): row['EV_gross_' + nm] = round(c['EV'] * l ** k, 4)
    row['EV_net_pt'] = round(c['EV'] * L['pt'] ** k * math.exp(-0.436 * share), 4)
    row['EV_net_if_maker_free'] = row['EV_gross_pt']; row['EV_net_if_charge_ci_hi_+0.348'] = round(c['EV'] * L['pt'] ** k * math.exp(0.348 * share), 4)
    v[r] = row; cells += 1
OUT['V203a_yes_pairs_ex_PTS3PT'] = v
# ---- IDEA-210
src = open(os.path.join(H, 'exp144_model_floor_75_vs_80.py')).read(); cut = src.index('def gstats'); e = {'__file__': os.path.join(H, 'exp144_model_floor_75_vs_80.py')}
exec(compile(src[:cut], 'e144', 'exec'), e); K = e['load'](); K = K[(K.league.isin(['nba', 'nhl'])) & (K.day <= '2026-11-27')].copy()
K['gm'] = K.ticker.str.split('-').str[1]
pool = K[(K.ask >= 0.50) & (K.ask <= 0.65) & (K.cal >= K.ask + 0.05)]
def hstat(x): return float(x.y.sum() / x.ask.sum())
g = {k: d for k, d in pool.groupby('gm')}; ks = list(g)
hb = np.array([hstat(__import__('pandas').concat([g[ks[i]] for i in rng.integers(0, len(ks), len(ks))])) for _ in range(B)])
h_c = hstat(pool); a_c = float(np.exp(np.log(pool.ask).mean()))
ch = HH['80']['chalk']; h_ch = ch['h']; a_ch = ch['geo_mean_ask']
ds = sorted(pool.day.unique())
OUT['IDEA210_anchor_pool'] = dict(n_legs=int(len(pool)), n_games=len(ks), n_days=len(ds), date_min=ds[0], date_max=ds[-1], TOO_SHORT=len(ds) < 14, h=round(h_c, 4), h_ci=[round(float(np.percentile(hb, 2.5)), 4), round(float(np.percentile(hb, 97.5)), 4)],
                                  geo_ask=round(a_c, 4), mean_cal=round(float(pool.cal.mean()), 4), hit=round(float(pool.y.mean()), 4), by_side=pool.groupby('side').size().to_dict(), by_league=pool.groupby('league').size().to_dict(),
                                  median_eligible_per_night=float(pool.groupby('day').size().median()), nights_with_1plus=int(pool.day.nunique()),
                                  chalk_base=dict(floor=80, h=h_ch, geo_ask=a_ch))
cheap_only = HH['none']['cheap']['rungs']
t = {}
for r in RUNGS:
    P = RU[r]['posted_ideas']; pct = RU[r]['PCT_piecewise']; pc = RU[r]['PCT_piecewise_ci']; sd = (math.log(pc[1]) - math.log(pc[0])) / 3.92; row = {}
    for j in (1, 2, 3):
        n_ch = max(0, math.ceil((math.log(P) - j * math.log(1 / a_c)) / math.log(1 / a_ch)))
        ev = pct * h_c ** j * h_ch ** n_ch
        sim = np.exp(rng.normal(math.log(pct), sd, B)) * hb[:B] ** j * h_ch ** n_ch
        row[f'j{j}'] = dict(n_chalk=n_ch, legs=n_ch + j, EV=round(ev, 4), EV_ci=[round(float(np.percentile(sim, 2.5)), 4), round(float(np.percentile(sim, 97.5)), 4)]); cells += 1
    row['chalk_only_80_EV'] = HH['80']['chalk']['rungs'][r]['EV']; row['cheap_only_no_floor_EV'] = cheap_only[r]['EV']; t[r] = dict(posted=P, **row)
OUT['IDEA210_rungs'] = t; OUT['m_cells'] = cells
json.dump(OUT, open(os.path.join(H, 'exp154_variants_arith_results.json'), 'w'), indent=1)
print(json.dumps(OUT['IDEA210_anchor_pool'], indent=0)); 
for r in RUNGS: print(r, t[r])
for r in RUNGS: print('V203a', r, OUT['V203a_yes_pairs_ex_PTS3PT'][r])
