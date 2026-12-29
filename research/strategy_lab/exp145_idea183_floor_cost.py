#!/usr/bin/env python3
"""Exp 145 part 2 (IDEA-183, INFO ONLY, not a build rule): what does the 80% calibrated model floor cost per ladder rung?  PAPER / OFFLINE / quote-only: reads recorded pool.json snapshots (git blobs + working copy) and k_legs; no RFQ, no order, no network.
cost per logmult c = -ln(1+r/100)/ln(1/ask); retained value of a rung with total multiplier M = exp(-c ln M) = prod(1+r_i/100) (r includes the per-leg fee).  EV-at-posted additionally credits that a combo pays ONE fee, not one per leg.
No-floor r per leg: Exp 143 pooled league x side x band (U1 props, n>=100, >=14 days).  Floor r per leg: k_legs legs with calibrated p >= .80 in the same league x side x band (n>=100 and >=14 days, else the no-floor cell is used and flagged).
Rebuild = Exp 143 ILP (minimise sum -ln(1+r_i/100) s.t. sum ln(1/ask) in [ln M, ln M+.15], one rung per player/series, <=2 legs per game, <=60 legs, clean injury, BADG excluded from 16:37 pool on)."""
import os, sys, json, math, zlib, subprocess, collections, numpy as np, pandas as pd
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import exp143_idea178_tickets as X
import exp144_model_floor_75_vs_80 as E
B = 2000; MULTS = [50, 100, 250, 500, 750, 1000]; BANDS = X.BANDS; FL = .80
K = E.load(); K = K[K.cal.notna() & K.win.isin(['early', 'late'])].copy()
def bandof(a):
    for n, lo, hi in BANDS:
        if lo <= a < hi: return n
K['band'] = K.a.map(bandof)
def cost_ci(x, cid):
    g = x.groupby('game'); s = g.r.sum().values; n = g.size().values.astype(float); sa = g.a.sum().values
    k = np.random.default_rng(zlib.crc32(cid.encode())).integers(0, len(s), (B, len(s))); r = s[k].sum(1) / n[k].sum(1); a = sa[k].sum(1) / n[k].sum(1)
    c = -np.log1p(r / 100) / np.log(1 / a); r0 = s.sum() / n.sum(); a0 = sa.sum() / n.sum(); c0 = -math.log1p(r0 / 100) / math.log(1 / a0)
    return dict(n=int(n.sum()), n_games=len(s), n_days=int(x.day.nunique()), mean_ask=float(a0), r=float(r0), r_ci=[float(np.percentile(r, 2.5)), float(np.percentile(r, 97.5))], cost=float(c0), cost_ci=[float(np.percentile(c, 2.5)), float(np.percentile(c, 97.5))], hit=float(x.y.mean()))
FLOORCELL = {}; TAB = []
for (lg, sd, bn), x in K[K.league.isin(['nba', 'nhl']) & (K.family.str.startswith('player_'))].groupby(['league', 'side', 'band']):
    xp = x[x.cal >= FL]
    if len(xp) >= 100 and xp.day.nunique() >= 14: FLOORCELL[(lg, sd, bn)] = float(xp.r.mean())
    if len(xp) >= 30: TAB.append(dict(arm='floor cal>=.80', league=lg, side=sd, band=bn, **cost_ci(xp, f'E145|c|floor|{lg}|{sd}|{bn}')))
    xn = x[x.cal < FL]
    if len(xn) >= 30: TAB.append(dict(arm='below floor (k_legs)', league=lg, side=sd, band=bn, **cost_ci(xn, f'E145|c|below|{lg}|{sd}|{bn}')))
# exp143 no-floor pooled cell (U1) with mean ask and CI
for (lg, sd), d in X.P1.groupby(['lg', 'side']):
    for bn, lo, hi in BANDS:
        x = d[(d.a >= lo) & (d.a < hi)]
        if len(x) >= 100 and x.day.nunique() >= 14:
            x = x.rename(columns={'gm': 'game'}) if 'gm' in x.columns else x
            TAB.append(dict(arm='no floor (U1 pooled, Exp 143)', league=lg, side=sd, band=bn, **cost_ci(x, f'E145|c|u1|{lg}|{sd}|{bn}')))
T = pd.DataFrame(TAB)
def r_nofloor(leg): return X.POOLC.get((leg['sport'], leg['side'], X.bnd(leg['ask'])))
def make_r(floor):
    def f(leg, mode='pool'):
        b = X.bnd(leg['ask']); k = (leg['sport'], leg['side'], b)
        if floor:
            if k in FLOORCELL: return FLOORCELL[k], 'floor_cell'
            if k in X.POOLC: return X.POOLC[k], 'FALLBACK_nofloor_cell'
            return None, 'no_cell'
        return (X.POOLC[k], 'pooled_band') if k in X.POOLC else (None, 'no_cell')
    return f
POOLS = X.POOLS + [('current18:31', None, 'research/live_snipe/dec02_hp/pool.json', '2026-12-02T18:31:29-08:00')]
def pool_for(name):
    for n, c, path, built in POOLS:
        if n != name: continue
        raw = open(os.path.join(X.ROOT, path)).read() if path else subprocess.check_output(['git', 'show', f'{c}:research/live_snipe/dec02_hp/pool.json'], cwd=X.ROOT).decode()
        return json.loads(raw)
def build_legs(pool, name):
    cal = {c['t']: c.get('cal_use', c.get('cal_p', c.get('model_p'))) for c in pool['legs']}
    U = X.pool_legs(pool, prerule=(name == 'slate14:50'), badg=(name in ('f7946b5c8', 'e03aec555', 'current18:31')))
    for u in U: u['cal'] = cal.get(u['ticker'])
    return U
def summarize(sel, rf):
    a = np.array([l['ask'] for l in sel]); rr = np.array([rf(l)[0] for l in sel]); fee = 0.07 * a * (1 - a); P = float(a.prod()); M = 1 / P
    ret = float(np.prod(1 + rr / 100)); retn = float(np.prod(1 + rr / 100 + fee)); evp = retn / (1 + 0.07 * P * (1 - P)) * 1.0
    return dict(n_legs=len(sel), posted_mult=M, mean_ask=float(a.mean()), min_ask=float(a.min()), max_ask=float(a.max()), retained=ret, cost_per_logmult=float(-math.log(ret) / math.log(M)), retained_no_leg_fee=retn, ev_per_1_posted_one_combo_fee=float(evp),
                bands=dict(collections.Counter(X.bnd(l['ask']) for l in sel)), sides=dict(collections.Counter(f"{l['sport']} {l['side']}" for l in sel)), exp_misses_at_ask=float((1 - a).sum()), games=len({l['game'] for l in sel}))
# ask distribution of every pool leg (can the 0.05-0.30 long-shot legs be priced from the snapshots at all?)
R = dict(cost_table=T.to_dict('records'), floor_cells=[dict(league=k[0], side=k[1], band=k[2], r=v) for k, v in FLOORCELL.items()], pools={})
rf0, rf1 = make_r(False), make_r(True)
for name, *_ in POOLS:
    pool = pool_for(name); U = build_legs(pool, name); Uf = [u for u in U if u['cal'] is not None and u['cal'] >= FL]
    info = dict(built=pool.get('built_pt'), eligible_legs=len(U), floor_legs=len(Uf), floor_legs_by=dict(collections.Counter(f"{u['sport']} {u['side']} {X.bnd(u['ask'])}" for u in Uf)),
                eligible_by=dict(collections.Counter(f"{u['sport']} {u['side']} {X.bnd(u['ask'])}" for u in U)), floor_ask_mean=float(np.mean([u['ask'] for u in Uf])) if Uf else None, floor_ask_q=[float(np.percentile([u['ask'] for u in Uf], q)) for q in (10, 50, 90)] if Uf else None,
                floor_logmult_cap_2_per_game=None, rungs={})
    # most multiplier the floor pool can ever reach (1 leg per player, <=2 per game, <=60 legs, greedy lowest ask)
    def cap_mult(Z):
        best = {}; 
        for u in sorted(Z, key=lambda u: u['ask']):
            best.setdefault(u['pkey'], u)
        cnt = collections.Counter(); tot = 0; n = 0
        for u in sorted(best.values(), key=lambda u: u['ask']):
            if cnt[u['game']] >= 2 or n >= 60: continue
            cnt[u['game']] += 1; tot += math.log(1 / u['ask']); n += 1
        return math.exp(tot), n
    info['max_mult_floor_pool'], info['max_mult_floor_n'] = cap_mult(Uf) if Uf else (1, 0); info['max_mult_nofloor_pool'], info['max_mult_nofloor_n'] = cap_mult(U)
    info['rungs_uncapped'] = {}
    for M in MULTS:
        row = {}; rowu = {}
        for arm, Z, rf in (('nofloor', U, rf0), ('floor', Uf, rf1), ('floor_at_nofloor_cell_r', Uf, rf0)):
            X.r_of = rf; sel = X.solve(Z, M, cap=60, gcap=2) if Z else None
            row[arm] = summarize(sel, rf) if sel else None
            selu = X.solve(Z, M, cap=60, gcap=None) if Z else None
            rowu[arm] = dict(summarize(selu, rf), max_per_game=max(collections.Counter(l['game'] for l in selu).values())) if selu else None
        info['rungs'][M] = row; info['rungs_uncapped'][M] = rowu
    R['pools'][name] = info
json.dump(R, open(os.path.join(H, 'exp145_idea183_results.json'), 'w'), indent=1, default=str); print('done')
