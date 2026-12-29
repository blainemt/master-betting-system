#!/usr/bin/env python3
"""Exp 136 (Blaine via Grok Bot, Dec 2 2026 6:11 PM PT): are NO legs on basketball threes (3PM) and high points alt lines at NO ask >= 0.85 especially good?
PAPER / READ-ONLY / EXPLORATORY.  No RFQ, no builder/placer/prereg_auto change.
DATA (what exists): Kalshi basketball prop history in this repo starts 2026-10 and our graded sides run 2026-11-06..11-30 (nothing from 2021+ exists).  "Hold out 2026-27" is therefore impossible:
  the only season is 2026-27.  Out-of-sample = time split inside it: thresholds are picked on EARLY (event dates Nov 6-16), evaluated on LATE (Nov 17-27).  Nov 28-29 BARRED shown apart (never used to pick); Nov 30 held out, shown once.
 U1 exp43_cache (Exp 43/87 loader, S-2h hourly candle: YES a = yes_ask, NO a = 1 - yes_bid, 0 < bid <= ask < 1; NO outcome = 1 - YES settlement value; scalar settlements (DNP) keep their fractional value, i.e. fair value, not void).
    ALL rungs of NBA PTS/3PT/REB/AST (+PRA/STL/BLK and NHL series as controls).  No model saturation exists in this universe (it is the public market, not model legs); clamp artifacts are tested with a tight-spread (<=0.03) row and an ask-0.95-0.99 band.
 U2 k_legs.parquet (model-covered paper-trial legs, NO asks only up to 0.90): 448 saturated rows (model_p_raw>=0.999 or <=0.001) excluded, SENSITIVITY row with them included.
 U3 exp73_idea107_legs.json (92 settled real Kalshi combo tickets, 1,280 legs, 433 NO legs): unique NO basketball legs, hit vs ask.
r = (y - a - 0.07*a*(1-a))*100 per leg (pp per $1 of leg cost).  h = sum(y)/sum(a).  Pooled NBA 0.87-0.99 YES+NO benchmark r = -2.12 (Exp 87), pooled haircut h = 0.9841.
Game-clustered bootstrap B=2000, seed 136.  IDEA-56: n_days < 14 -> TOO SHORT (printed on every cell).
STACKS (part 3): for each pool (ask in [0.85,0.99], one rung per player = the rung nearest 0.90, Nov 6-27 only) a ticket = n distinct player-legs drawn uniformly without replacement from ONE night's pool (so same-game legs appear at their natural frequency and settle with their real outcomes),
  nights with pool >= n only.  Exact expectations over all subsets via elementary symmetric polynomials: E[J]=e_n(y)/C(N,n) (all-hit), E[P]=e_n(a)/C(N,n) (ask product), E[P^2]=e_n(a^2)/C(N,n), single combo fee 0.07*P*(1-P) per contract,
  EV per $ spent = (E[J]-E[P]-fee)/(E[P]+fee) (1 contract per ticket).  Compared with (a) ask product, (b) ask product x 0.9841^n (pooled per-leg haircut).  CI = game-clustered bootstrap (resample games, rebuild nights, B=300).
"""
import os, sys, json, math, numpy as np, pandas as pd, datetime as dt
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.abspath(os.path.join(H, '..')); ROOT = os.path.abspath(os.path.join(R, '..')); C = os.path.join(H, 'exp43_cache')
rng = np.random.default_rng(136); B = 2000; OUT = {'exp': 136, 'paper': True}
H_POOL = 0.9841; POOL_R = -2.12
SER = {'nba': ['KXNBAPTS', 'KXNBAREB', 'KXNBAAST', 'KXNBA3PT', 'KXNBAPRA', 'KXNBASTL', 'KXNBABLK'], 'nhl': ['KXNHLPTS', 'KXNHLAST', 'KXNHLGOAL', 'KXNHLSAVE']}
FAM = {'KXNBAPTS': 'pts', 'KXNBA3PT': '3pm', 'KXNBAREB': 'reb', 'KXNBAAST': 'ast', 'KXNBAPRA': 'pra', 'KXNBASTL': 'stl', 'KXNBABLK': 'blk', 'KXNHLPTS': 'nhl_pts', 'KXNHLAST': 'nhl_ast', 'KXNHLGOAL': 'nhl_goal', 'KXNHLSAVE': 'nhl_save'}
MON = dict(JAN=1, FEB=2, MAR=3, APR=4, MAY=5, JUN=6, JUL=7, AUG=8, SEP=9, OCT=10, NOV=11, DEC=12)
def ev_date(ev): s = ev.split('-')[1]; return dt.date(2000 + int(s[:2]), MON[s[2:5]], int(s[5:7]))
sn = json.load(open(os.path.join(C, 'snapshots.json'))); mk = {}
for lg, ss in SER.items():
    for s in ss:
        for m in json.load(open(os.path.join(C, f'mk_{s}.json'))): mk[m['ticker']] = (lg, s, m)
rows = []
for t, v in sn['snaps'].items():
    if t not in mk: continue
    lg, s, m = mk[t]; c = v['c']
    if not (v['T'] - 3600 <= c['ts'] <= v['T']) or c['bid'] is None or c['ask'] is None: continue
    bid, ask = float(c['bid']), float(c['ask'])
    if not (0 < bid <= ask < 1): continue
    try: d = ev_date(m['event_ticker'])
    except Exception: continue
    res = m.get('result'); sv = float(m['settlement_value_dollars']) if m.get('settlement_value_dollars') is not None else None
    yv = 1.0 if res == 'yes' else 0.0 if res == 'no' else sv
    if yv is None: continue
    seg = t.split('-')
    for side, a, y in (('yes', ask, yv), ('no', round(1 - bid, 4), 1 - yv)):
        rows.append(dict(lg=lg, fam=FAM[s], ticker=t, side=side, a=a, y=y, binary=res in ('yes', 'no'), day=d.isoformat(), gm=lg + ':' + seg[1], player=seg[1] + '-' + seg[2], thr=m.get('floor_strike'), spread=ask - bid))
D = pd.DataFrame(rows); D['r'] = (D.y - D.a - 0.07 * D.a * (1 - D.a)) * 100; D['raw'] = (D.y - D.a) * 100
def win(d):
    if d in ('2026-11-28', '2026-11-29'): return 'barred'
    if d == '2026-11-30': return 'nov30'
    return 'early' if d <= '2026-11-16' else 'late'
D['win'] = D.day.map(win)
D['prim'] = D.win.isin(['early', 'late'])
OUT['universe_U1'] = dict(rows=len(D), date_min=D.day.min(), date_max=D.day.max(), n_days=int(D.day.nunique()))
def thr_b(f, t):
    cuts = {'3pm': [(0, 1.5, '<=1.5'), (1.5, 2.5, '2.5'), (2.5, 3.5, '3.5'), (3.5, 99, '>=4.5')],
            'pts': [(0, 14.9, '<15'), (14.9, 19.9, '15-19.5'), (19.9, 24.9, '20-24.5'), (24.9, 29.9, '25-29.5'), (29.9, 99, '>=30')],
            'reb': [(0, 4.9, '<5'), (4.9, 7.9, '5-7.5'), (7.9, 10.9, '8-10.5'), (10.9, 99, '>=11')],
            'ast': [(0, 2.9, '<3'), (2.9, 4.9, '3-4.5'), (4.9, 7.9, '5-7.5'), (7.9, 99, '>=8')]}.get(f)
    if cuts is None or t is None or pd.isna(t): return 'all'
    for lo, hi, n in cuts:
        if lo < t <= hi: return n
    return 'all'
D['thr_b'] = [thr_b(f, t) for f, t in zip(D.fam, D.thr)]
ABANDS = [('0.70-0.85', .70, .85), ('0.85-0.90', .85, .90), ('0.90-0.95', .90, .95), ('0.95-0.99', .95, .9901), ('0.85-0.99', .85, .9901)]  # half-open [lo, hi)
def boot(x, col='r', seed=136, Bn=B):
    g = x.groupby('gm')[col].agg(['sum', 'size']); k = np.random.default_rng(seed).integers(0, len(g), (Bn, len(g)))
    v = g['sum'].values[k].sum(1) / g['size'].values[k].sum(1); return [round(float(q), 2) for q in np.percentile(v, [2.5, 97.5])]
def cell(x, ci=True):
    if len(x) == 0: return dict(n=0)
    days = sorted(x.day.unique()); o = dict(n=int(len(x)), n_games=int(x.gm.nunique()), n_days=len(days), date_min=days[0], date_max=days[-1], TOO_SHORT_IDEA56=len(days) < 14,
        hit=round(float(x.y.mean()), 4), mean_ask=round(float(x.a.mean()), 4), hit_minus_ask_pp=round(float(x.raw.mean()), 2), r_fee_adj=round(float(x.r.mean()), 2),
        h_hit_over_ask=round(float(x.y.sum() / x.a.sum()), 4), r_minus_pool_pp=round(float(x.r.mean()) - POOL_R, 2), scalar_share=round(float((~x.binary).mean()), 4))
    if ci and len(x) >= 30: o['ci95_r'] = boot(x, 'r'); o['ci95_hit_minus_ask'] = boot(x, 'raw')
    return o
def rowset(x):
    return {n: cell(x[(x.a >= lo) & (x.a < hi)]) for n, lo, hi in ABANDS}
# ---------- Part 1/2: NO legs by family x ask band x window; and by threshold
FAMS = ['3pm', 'pts', 'reb', 'ast']
P12 = {}
NOx = D[(D.side == 'no') & (D.lg == 'nba') & D.fam.isin(FAMS)]
for f in FAMS:
    x = NOx[NOx.fam == f]; P12[f] = {w: rowset(x[x.win.isin(ws)]) for w, ws in (('primary_nov06_27', ['early', 'late']), ('early_nov06_16', ['early']), ('late_nov17_27', ['late']), ('BARRED_nov28_29', ['barred']), ('held_out_nov30', ['nov30']))}
OUT['P12_NO_family_by_ask_band_by_window'] = P12
# threshold cells, NO ask 0.85-0.99, primary + early + late + barred
PT = {}
for f in FAMS:
    for tb in sorted(NOx[NOx.fam == f].thr_b.unique()):
        x = NOx[(NOx.fam == f) & (NOx.thr_b == tb) & (NOx.a >= .85) & (NOx.a < .9901)]
        PT[f'{f}|line {tb}'] = {w: cell(x[x.win.isin(ws)], ci=True) for w, ws in (('primary', ['early', 'late']), ('early', ['early']), ('late', ['late']), ('BARRED', ['barred']))}
        x2 = NOx[(NOx.fam == f) & (NOx.thr_b == tb) & (NOx.a >= .70) & (NOx.a < .85)]
        PT[f'{f}|line {tb}']['contrast_ask_0.70-0.85_primary'] = cell(x2[x2.prim])
OUT['P12_NO_by_line_threshold_ask_0.85_0.99'] = PT
# freeze rule on EARLY slice only: cell (family x line bucket) with n_early >= 100 and r_early > 0 on NO ask 0.85-0.99 ; evaluated on LATE and BARRED
SELECTED = {}; early_table = {}
for k, v in PT.items():
    e = v['early']
    if e.get('n', 0) >= 100:
        early_table[k] = dict(n=e['n'], r=e['r_fee_adj'])
        if e['r_fee_adj'] > 0: SELECTED[k] = dict(early=e, late=v['late'], BARRED=v['BARRED'])
OUT['rule_early_slice'] = 'cells (family x line bucket) with NO ask 0.85-0.99, n_early>=100 and early r>0 are selected on Nov 6-16 only, then scored on late Nov 17-27 and barred Nov 28-29'
OUT['early_cells_n_ge_100'] = early_table; OUT['SELECTED_on_early'] = SELECTED
# pooled hypothesis group: NO 3pm + pts ask>=0.85 ; early->late
def grp(x): return x[(x.a >= .85) & (x.a < .9901)]
HYP = {}
for name, fs in (('NO 3pm+pts ask>=0.85', ['3pm', 'pts']), ('NO reb+ast ask>=0.85', ['reb', 'ast']), ('NO 3pm only', ['3pm']), ('NO pts only', ['pts'])):
    x = grp(NOx[NOx.fam.isin(fs)]); HYP[name] = {w: cell(x[x.win.isin(ws)]) for w, ws in (('primary', ['early', 'late']), ('early', ['early']), ('late', ['late']), ('BARRED', ['barred']), ('nov30', ['nov30']))}
    HYP[name]['SENS_binary_only_primary'] = cell(x[x.prim & x.binary]); HYP[name]['SENS_tight_spread_le_0.03_primary'] = cell(x[x.prim & (x.spread <= 0.03)])
    HYP[name]['scalar_legs_primary'] = cell(x[x.prim & ~x.binary], ci=False)
    HYP[name]['no_ask_ge_0.95_excluded_primary_(0.85-0.95)'] = cell(x[x.prim & (x.a < .95)])
OUT['HYP_pooled_groups'] = HYP
# controls on the same single-leg metric (ask 0.85-0.99, primary)
CTRL = {}
for name, sd, lg, fs in (('NO NBA PRA/STL/BLK (control)', 'no', 'nba', ['pra', 'stl', 'blk']), ('NO NHL props (control)', 'no', 'nhl', ['nhl_pts', 'nhl_ast', 'nhl_goal']), ('YES NBA 3pm+pts', 'yes', 'nba', ['3pm', 'pts']), ('YES NBA reb+ast', 'yes', 'nba', ['reb', 'ast']), ('YES NBA all 7 series', 'yes', 'nba', list(FAM.values())[:7])):
    x = D[(D.side == sd) & (D.lg == lg) & D.fam.isin(fs)]; x = grp(x)
    CTRL[name] = {w: cell(x[x.win.isin(ws)]) for w, ws in (('primary', ['early', 'late']), ('early', ['early']), ('late', ['late']), ('BARRED', ['barred']))}
x = grp(NOx); CTRL['NO NBA 3pm+pts+reb+ast (all four)'] = {w: cell(x[x.win.isin(ws)]) for w, ws in (('primary', ['early', 'late']), ('early', ['early']), ('late', ['late']), ('BARRED', ['barred']))}
OUT['controls_single_leg_ask_0.85_0.99'] = CTRL
# ---------- U2: k_legs
K = pd.read_parquet(os.path.join(R, 'mass_search/data/k_legs.parquet')); satm = (K.model_p_raw >= 0.999) | (K.model_p_raw <= 0.001); OUT['U2_saturated_rows'] = int(satm.sum())
K = K[(K.league == 'nba') & (K.side == 'no') & K.family.isin(['player_threes', 'player_points', 'player_rebounds', 'player_assists'])].copy()
K['sat'] = satm.reindex(K.index); K['y'] = K.y.astype(float); K['r'] = (K.y - K.ask - 0.07 * K.ask * (1 - K.ask)) * 100; K['raw'] = (K.y - K.ask) * 100; K['gm'] = K.game
def kcell(x):
    if not len(x): return dict(n=0)
    days = sorted(x.day.unique()); o = dict(n=len(x), n_games=int(x.gm.nunique()), n_days=len(days), date_min=days[0], date_max=days[-1], TOO_SHORT_IDEA56=len(days) < 14, hit=round(float(x.y.mean()), 4), mean_ask=round(float(x.ask.mean()), 4), mean_model_p=round(float(x.model_p.mean()), 4), hit_minus_ask_pp=round(float(x.raw.mean()), 2), r_fee_adj=round(float(x.r.mean()), 2), h=round(float(x.y.sum() / x.ask.sum()), 4))
    if len(x) >= 30:
        o['ci95_r'] = boot(x, 'r'); o['ci95_hit_minus_ask'] = boot(x, 'raw')
    return o
U2 = {}
for f, nm in (('player_threes', '3pm'), ('player_points', 'pts'), ('player_rebounds', 'reb'), ('player_assists', 'ast')):
    U2[nm] = {}
    for bn, lo, hi in ABANDS[:2] + [('0.85-0.99', .85, .9901)]:
        xx = K[(K.family == f) & (K.ask >= lo) & (K.ask < hi)]
        pr = xx[~xx.day.isin(['2026-11-28', '2026-11-29'])]
        U2[nm][bn] = dict(primary_nov06_27_excl_saturated=kcell(pr[~pr.sat]), primary_incl_saturated_SENS=kcell(pr), BARRED_nov28_29=kcell(xx[xx.day.isin(['2026-11-28', '2026-11-29']) & ~xx.sat]),
                          alt_only_primary=kcell(pr[(~pr.sat) & (pr.mtype == 'alt')]))
OUT['U2_k_legs_NO_nba_by_family_ask_band'] = U2
xx = K[(K.family.isin(['player_threes', 'player_points'])) & (K.ask >= .85) & ~K.sat & ~K.day.isin(['2026-11-28', '2026-11-29'])]
OUT['U2_NO_3pm_pts_ask_ge_0.85_primary'] = dict(excl_saturated=kcell(xx), incl_saturated_SENS=kcell(K[(K.family.isin(['player_threes', 'player_points'])) & (K.ask >= .85) & ~K.day.isin(['2026-11-28', '2026-11-29'])]))
# ---------- U3: real tickets
L = pd.DataFrame(json.load(open(os.path.join(H, 'exp73_idea107_legs.json')))); L['fam'] = L.leg.str.extract(r'^(KX[A-Z0-9]+)-')[0]
FA3 = {'KXNBA3PT': '3pm', 'KXNBAPTS': 'pts', 'KXNBAREB': 'reb', 'KXNBAAST': 'ast'}
Lu = L.drop_duplicates(['leg', 'side']).copy(); Lu['fa'] = Lu.fam.map(FA3); Lu['gm'] = Lu.game
def tcell(x):
    if not len(x): return dict(n=0)
    nd = sorted(x.night.unique()); return dict(n_unique_legs=len(x), n_games=int(x.gm.nunique()), n_days=len(nd), date_min=nd[0], date_max=nd[-1], TOO_SHORT_IDEA56=len(nd) < 14, hit=round(float(x.y.mean()), 4), mean_ask=round(float(x.a.mean()), 4), hit_minus_ask_pp=round(float((x.y - x.a).mean() * 100), 2),
                      r_fee_adj=round(float(((x.y - x.a - .07 * x.a * (1 - x.a)) * 100).mean()), 2))
U3 = {}
for nm, x in (('NO basketball 3pm/pts/reb/ast all asks', Lu[(Lu.side == 'no') & Lu.fa.notna()]), ('NO basketball ask>=0.85', Lu[(Lu.side == 'no') & Lu.fa.notna() & (Lu.a >= .85)]), ('NO 3pm+pts ask>=0.85', Lu[(Lu.side == 'no') & Lu.fa.isin(['3pm', 'pts']) & (Lu.a >= .85)]),
              ('YES basketball ask>=0.85', Lu[(Lu.side == 'yes') & Lu.fa.notna() & (Lu.a >= .85)])):
    U3[nm] = dict(not_barred=tcell(x[~x.barred]), BARRED=tcell(x[x.barred]))
OUT['U3_real_settled_tickets_unique_legs'] = U3
# ---------- Part 3: stacks via elementary symmetric polynomials
def esym(vals_list, n):
    """vals_list: arrays shape (3, N) stacked [y, a, a^2]; returns e_n for each / C(N,n)"""
    V = np.asarray(vals_list); N = V.shape[1]
    e = np.zeros((3, n + 1)); e[:, 0] = 1.0
    for i in range(N):
        e[:, 1:] = e[:, 1:] + e[:, :-1] * V[:, i:i + 1]
    return e[:, n] / math.comb(N, n)
def pool(x):
    x = x[(x.a >= .85) & (x.a < .9901) & x.prim].copy(); x['dd'] = (x.a - .9).abs(); x = x.sort_values(['dd', 'ticker']).drop_duplicates(['day', 'player']); return x
def stack_stats(x, ns, gm_resample=None):
    out = {}
    byday = {d: g for d, g in x.groupby('day')}
    for n in ns:
        EJ = EP = EP2 = 0.0; nn = 0
        for d, g in byday.items():
            if len(g) < n: continue
            v = esym([g.y.values, g.a.values, g.a.values ** 2], n); EJ += v[0]; EP += v[1]; EP2 += v[2]; nn += 1
        if nn == 0: out[n] = None; continue
        EJ /= nn; EP /= nn; EP2 /= nn; fee = .07 * (EP - EP2)
        out[n] = dict(n_nights=nn, EJ=EJ, EP=EP, fee=fee, EV=(EJ - EP - fee) / (EP + fee), EJ_over_EP=EJ / EP, EPh=EP * H_POOL ** n, EV_b=(EP * H_POOL ** n - EP - fee) / (EP + fee))
    return out
NS = [15, 20, 30, 40, 60]
POOLS = {'NO 3pm+pts (hypothesis)': D[(D.side == 'no') & D.fam.isin(['3pm', 'pts']) & (D.lg == 'nba')], 'NO reb+ast': D[(D.side == 'no') & D.fam.isin(['reb', 'ast']) & (D.lg == 'nba')],
         'NO NBA all four (3pm/pts/reb/ast)': D[(D.side == 'no') & D.fam.isin(FAMS) & (D.lg == 'nba')], 'NO NBA PRA/STL/BLK (control)': D[(D.side == 'no') & D.fam.isin(['pra', 'stl', 'blk']) & (D.lg == 'nba')],
         'NO NHL props (control)': D[(D.side == 'no') & (D.lg == 'nhl')], 'YES NBA 3pm+pts': D[(D.side == 'yes') & D.fam.isin(['3pm', 'pts']) & (D.lg == 'nba')], 'YES NBA reb+ast': D[(D.side == 'yes') & D.fam.isin(['reb', 'ast']) & (D.lg == 'nba')],
         'YES NBA all four': D[(D.side == 'yes') & D.fam.isin(FAMS) & (D.lg == 'nba')]}
STK = {}; NB = 300
for nm, x in POOLS.items():
    p = pool(x); base = stack_stats(p, NS)
    sizes = p.groupby('day').size()
    boots = {n: [] for n in NS}; games = p.gm.unique(); brng = np.random.default_rng(1360)
    byg = {g_: grp_ for g_, grp_ in p.groupby('gm')}
    for b in range(NB):
        pick = brng.choice(len(games), len(games)); parts = []
        for k, gi in enumerate(pick):
            q = byg[games[gi]].copy(); q['player'] = q.player + f'#{k}'; parts.append(q)
        pb = pd.concat(parts); st_ = stack_stats(pb, NS)
        for n in NS:
            if st_[n]: boots[n].append((st_[n]['EV'], st_[n]['EJ_over_EP'], st_[n]['EV_b']))
    res = {}
    for n in NS:
        s = base[n]
        if s is None: res[n] = dict(note='no night has a pool >= n'); continue
        ba = np.array(boots[n]) if boots[n] else None
        res[n] = dict(n_nights=s['n_nights'], TOO_SHORT_IDEA56=s['n_nights'] < 14, joint_hit_observed_all_hit=round(s['EJ'], 5), joint_ask_product_a=round(s['EP'], 5), joint_haircut_product_b=round(s['EPh'], 5),
                      ratio_joint_over_ask_product=round(s['EJ_over_EP'], 4), ratio_ci95=[round(float(q), 4) for q in np.percentile(ba[:, 1], [2.5, 97.5])] if ba is not None else None,
                      ratio_b_over_a=round(H_POOL ** n, 4), EV_per_dollar_actual_outcomes=round(s['EV'], 4), EV_ci95=[round(float(q), 4) for q in np.percentile(ba[:, 0], [2.5, 97.5])] if ba is not None else None, EV_per_dollar_at_haircut_b=round(s['EV_b'], 4), single_combo_fee_per_contract=round(s['fee'], 5))
    STK[nm] = dict(pool_legs=len(p), pool_nights=int(len(sizes)), pool_per_night_min_med_max=[int(sizes.min()), int(sizes.median()), int(sizes.max())], date_min=p.day.min(), date_max=p.day.max(), pool_hit=round(float(p.y.mean()), 4), pool_mean_ask=round(float(p.a.mean()), 4), pool_h=round(float(p.y.sum() / p.a.sum()), 4), by_n=res)
OUT['P3_stacks'] = STK
# same stacks on early->late split for the hypothesis pool and NO-all-four (pool on early and late separately)
SPLIT = {}
for nm in ('NO 3pm+pts (hypothesis)', 'NO NBA all four (3pm/pts/reb/ast)'):
    for w, ws in (('early', ['early']), ('late', ['late'])):
        x = POOLS[nm]; p = pool(x[x.win.isin(ws)]); s = stack_stats(p, [15, 30, 40])
        SPLIT[f'{nm} | {w}'] = {n: (dict(n_nights=v['n_nights'], joint_hit=round(v['EJ'], 5), ask_product=round(v['EP'], 5), ratio=round(v['EJ_over_EP'], 4), EV=round(v['EV'], 4)) if v else None) for n, v in s.items()}
OUT['P3_stack_early_vs_late'] = SPLIT
# barred Nov 28-29 stacks (shown only)
BAR = {}
for nm in ('NO 3pm+pts (hypothesis)', 'NO NBA all four (3pm/pts/reb/ast)', 'YES NBA all four'):
    x = POOLS[nm]; xb = x[(x.win == 'barred')].copy(); xb['prim'] = True; p = pool(xb); s = stack_stats(p, [15, 30])
    BAR[nm] = {n: (dict(n_nights=v['n_nights'], joint_hit=round(v['EJ'], 5), ask_product=round(v['EP'], 5), ratio=round(v['EJ_over_EP'], 4), EV=round(v['EV'], 4)) if v else None) for n, v in s.items()}; BAR[nm]['TOO_SHORT_IDEA56'] = True; BAR[nm]['n_days'] = 2
OUT['P3_stacks_BARRED_nov28_29_shown_only'] = BAR
# ---------- post-hoc supplement (NOT used to pick anything): high points alt lines pooled (NO pts line >= 25)
xh = NOx[(NOx.fam == 'pts') & (NOx.thr >= 24.9)]
SUP = {}
for nm_, xx_ in (('NO pts line>=25 ask 0.85-0.99', xh[(xh.a >= .85) & (xh.a < .9901)]), ('NO pts line>=25 ask 0.70-0.85 (contrast)', xh[(xh.a >= .70) & (xh.a < .85)]), ('NO pts line>=25 ask 0.85-0.95', xh[(xh.a >= .85) & (xh.a < .95)]), ('NO pts line>=25 ask 0.85-0.99 tight spread<=0.03', xh[(xh.a >= .85) & (xh.a < .9901) & (xh.spread <= .03)]), ('NO pts line>=25 ask 0.85-0.99 binary only', xh[(xh.a >= .85) & (xh.a < .9901) & xh.binary])):
    SUP[nm_] = {w: cell(xx_[xx_.win.isin(ws)]) for w, ws in (('primary', ['early', 'late']), ('early', ['early']), ('late', ['late']), ('BARRED', ['barred']), ('nov30', ['nov30']))}
OUT['POSTHOC_pts_line_ge25_NO'] = SUP
OUT['multiple_comparisons_note'] = f"{len(early_table)} early cells with n>=100 were screened; {len(SELECTED)} had early r>0.  P(at least 2 positive among 12 by chance when true r<0) is not small."
# game-clustering check: share of legs per game in a 30-leg draw from NO pool vs independence (variance of legs hit)
json.dump(OUT, open(os.path.join(H, 'exp136_no_side_basketball_results.json'), 'w'), indent=1, default=str)
print('done')
