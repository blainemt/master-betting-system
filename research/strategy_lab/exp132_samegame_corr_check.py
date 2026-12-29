#!/usr/bin/env python3
"""Exp 132 (SL-3 PRIORITY, Dec 2 2026 4:09 PM PT, Blaine via Grok Bot): how do same-game correlations change the joint hit rate of 15-40 leg parlays vs independence?  PAPER / READ-ONLY / EXPLORATORY.
Data: research/mass_search/data/k_legs.parquet (448 saturated rows removed: model_p_raw>=0.999 or <=0.001), exp73_idea107_legs.json (92 settled tickets, 1,280 legs; same file Exp 73 used), data/real_kalshi_combos.jsonl (Dec 2 forced tickets, shapes only, unsettled).
A. pair lift L = sum(y_i y_j) / sum(p_i p_j), p = ask * h_cell (h_cell = sum(y)/sum(ask) per league x family x side in the SAME window, so marginal miscalibration is removed and L isolates the correlation); also lift vs plain ask product (adds the haircut).
   Pairs: legs in the SAME game, different market root (no nested rungs, no YES+NO of one market).  Types: side combo (YY, NN, YN) x relation (same team, opposite team, same player/different family).  Game-clustered bootstrap B=1000 seed 132.
   Windows: PRIMARY Nov 6-27, BARRED Nov 28-29 shown apart.  Ask range [0.50, 0.94] (the 15-40 leg pool range); sensitivity [0.70, 0.94].
B. triple check of the pairwise-multiplicative assumption (same-team YES triples: observed lift vs L_pair^3).
C. ticket constructions: for the real ticket shapes, joint under (a) independence at ask, (b) independence at ask*h, (c) (b) x product of pair lifts (pairwise model, capped none); ratio c/b by leg-count bucket and cluster mix with CIs from the lift bootstrap.
D. overdispersion on settled tickets: D = sum_t (H_t - E_t)^2 / sum_t Var_t, null by simulating UNIQUE legs independently (shared legs across tickets stay shared), B=5000.
NOT testable from k_legs: team totals / spreads / game totals for NBA and NHL (k_legs has only NFL SPREAD/TOTAL, 14 games).  Said plainly in the report."""
import os, sys, re, json, itertools, math, numpy as np, pandas as pd
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.abspath(os.path.join(H, '..')); ROOT = os.path.abspath(os.path.join(R, '..')); sys.path.insert(0, H)
from lpe_common import holdout_line
rng = np.random.default_rng(132); B = 1000; OUT = {}
K = pd.read_parquet(os.path.join(R, 'mass_search/data/k_legs.parquet'))
sat = (K.model_p_raw >= 0.999) | (K.model_p_raw <= 0.001); OUT['saturated_rows_excluded'] = int(sat.sum()); K = K[~sat].copy()
K['y'] = K.y.astype(float); K['seg'] = K.ticker.str.split('-')
K['evcode'] = K.seg.str[1].str[7:]; K['tok'] = K.seg.str[2]; K['root'] = K.ticker.str.rsplit('-', n=1).str[0]
def win(d): return 'barred_nov28_29' if d in ('2026-11-28', '2026-11-29') else 'primary_nov06_27'
K['win'] = K.day.map(win)
def team_map(evcode, toks):
    best = None
    for la in (2, 3, 4):
        A_, B_ = evcode[:la], evcode[la:]
        if not (2 <= len(B_) <= 4): continue
        ok = sum(1 for t in toks if t.startswith(A_) or t.startswith(B_))
        if best is None or ok > best[0]: best = (ok, A_, B_)
    return best
def assign_team(df):
    team = {}
    for g, x in df.groupby('game'):
        props = x[x.family.str.startswith('player_')]
        bm = team_map(x.evcode.iat[0], set(props.tok))
        if not bm: continue
        _, A_, B_ = bm
        for idx, t, fam in zip(x.index, x.tok, x.family):
            if fam.startswith('player_'): team[idx] = A_ if t.startswith(A_) else B_ if t.startswith(B_) else None
            elif fam == 'SPREAD': m = re.match(r'[A-Z]+', t); team[idx] = (A_ if m and m.group(0) == A_ else B_ if m and m.group(0) == B_ else None)
            else: team[idx] = None
    return pd.Series(team)
K['team'] = assign_team(K)
OUT['team_parse_coverage_props'] = round(float(K[K.family.str.startswith('player_')].team.notna().mean()), 4)
K['cell'] = K.league + '|' + K.family + '|' + K.side
K['star'] = (K.proj_min.fillna(0) >= 30)
def pair_stats(L, hcell, label):
    """returns dict type-> per-game arrays (O, E, A, N) and index of games"""
    L = L.copy(); L['p'] = L.ask * L.cell.map(hcell).fillna(1.0)
    games = sorted(L.game.unique()); gi = {g: i for i, g in enumerate(games)}; acc = {}
    for g, x in L.groupby('game'):
        if len(x) < 2: continue
        y = x.y.values; a = x.ask.values; p = x.p.values; side = (x.side.values == 'no').astype(int); team = x.team.values; tok = x.tok.values; root = x.root.values
        fam = x.family.values; lg = x.league.iat[0]; blow = bool(x.blowout_high.eq(True).any()) if lg == 'nba' else None
        i, j = np.triu_indices(len(x), 1); m = root[i] != root[j]; i, j = i[m], j[m]
        if len(i) == 0: continue
        isprop = np.array([f.startswith('player_') for f in fam])
        pp = isprop[i] & isprop[j]
        sc = np.where(side[i] + side[j] == 0, 'YY', np.where(side[i] + side[j] == 2, 'NN', 'YN'))
        samep = (tok[i] == tok[j]) & pp
        st = (team[i] == team[j]) & pd.notna(team[i]) & pd.notna(team[j]) & ~samep; ot = (team[i] != team[j]) & pd.notna(team[i]) & pd.notna(team[j])
        rel = np.where(samep, 'sameplayer', np.where(st, 'sameteam', np.where(ot, 'oppteam', 'na')))
        kind = np.where(pp, 'prop-prop', np.where(isprop[i] | isprop[j], 'prop-gameline', 'gl-gl'))
        oy = y[i] * y[j]; ep = p[i] * p[j]; ea = a[i] * a[j]
        keys = [(lg, 'ALL', k_, s_, r_) for k_, s_, r_ in zip(kind, sc, rel)]
        extra = []
        if lg == 'nba':
            bl = 'blowflag' if blow else 'noblow'; both_star = x.star.values[i] & x.star.values[j]
            extra = [(lg, bl, k_, s_, r_) for k_, s_, r_ in zip(kind, sc, rel)] + [(lg, 'star_star', k_, s_, r_) if bs else None for k_, s_, r_, bs in zip(kind, sc, rel, both_star)]
        for keyset, idxs in ((keys, range(len(keys))), (extra, range(len(extra)))):
            for k_, o_, e_, a_ in zip(keyset, oy if keyset is keys else oy, ep, ea):
                pass
        # vectorised accumulation
        df = pd.DataFrame(dict(lg=lg, kind=kind, sc=sc, rel=rel, o=oy, e=ep, a=ea))
        grp = df.groupby(['lg', 'kind', 'sc', 'rel']).agg(O=('o', 'sum'), E=('e', 'sum'), A=('a', 'sum'), N=('o', 'size'))
        for (lg_, k_, s_, r_), row in grp.iterrows():
            acc.setdefault((lg_, 'ALL', k_, s_, r_), {})[gi[g]] = (row.O, row.E, row.A, row.N)
        if lg == 'nba':
            for tag, msk in (('blowflag' if blow else 'noblow', np.ones(len(i), bool)), ('star_star', x.star.values[i] & x.star.values[j])):
                if msk.sum() == 0: continue
                d2 = df[msk]; g2 = d2.groupby(['lg', 'kind', 'sc', 'rel']).agg(O=('o', 'sum'), E=('e', 'sum'), A=('a', 'sum'), N=('o', 'size'))
                for (lg_, k_, s_, r_), row in g2.iterrows(): acc.setdefault((lg_, tag, k_, s_, r_), {})[gi[g]] = (row.O, row.E, row.A, row.N)
    return acc, len(games)
def summarize(acc, ngames, nboot=B, minpairs=300, mingames=8):
    res = {}; draws = {}; pick = rng.integers(0, ngames, (nboot, ngames))
    for key, d in acc.items():
        arr = np.zeros((ngames, 4)); 
        for gidx, v in d.items(): arr[gidx] = v
        if arr[:, 3].sum() < minpairs or len(d) < mingames: continue
        O, E, A, N = arr.T; L = O.sum() / E.sum(); La = O.sum() / A.sum()
        bl = O[pick].sum(1) / np.maximum(E[pick].sum(1), 1e-12)
        res['|'.join(map(str, key))] = dict(n_pairs=int(N.sum()), n_games=int(len(d)), L_corr=round(float(L), 3), ci95=[round(float(x), 3) for x in np.percentile(bl, [2.5, 97.5])], L_vs_ask_product=round(float(La), 3), obs_cohits=int(O.sum()), exp_cohits_indep_calibrated=round(float(E.sum()), 1))
        draws['|'.join(map(str, key))] = bl
    return res, draws
def pooled_h(L): g = L.groupby('cell').agg(y=('y', 'sum'), a=('ask', 'sum'), n=('y', 'size')); h = (g.y / g.a).where(g.n >= 100, 0.9841); return h.to_dict()
PR = {}
for rngname, (lo, hi) in {'ask_050_094': (0.50, 0.94), 'ask_070_094': (0.70, 0.94)}.items():
    for w in ('primary_nov06_27', 'barred_nov28_29'):
        Lw = K[(K.win == w) & (K.ask >= lo) & (K.ask <= hi)]
        hc = pooled_h(Lw) if w == 'primary_nov06_27' else HC_PRIMARY
        if w == 'primary_nov06_27' and rngname == 'ask_050_094': HC_PRIMARY = hc
        acc, ng = pair_stats(Lw, hc, f'{rngname}|{w}')
        res, dr = summarize(acc, ng, minpairs=300 if w == 'primary_nov06_27' else 150, mingames=8 if w == 'primary_nov06_27' else 3)
        PR[f'{rngname}|{w}'] = dict(h_cells={k: round(v, 4) for k, v in hc.items() if k in set(Lw.cell)}, windows=holdout_line(list(Lw.day), list(Lw.game), w), table=res)
        if w == 'primary_nov06_27' and rngname == 'ask_050_094': DR_PRIMARY = dr; RES_PRIMARY = res
OUT['A_pair_lift'] = PR
# ---------------- B. triples: same-team YES triples (distinct players), primary, ask .50-.94
def triples(L, hc, lg):
    L = L[(L.league == lg) & (L.side == 'yes') & L.family.str.startswith('player_') & L.team.notna()].copy(); L['p'] = L.ask * L.cell.map(hc).fillna(1.0)
    games = sorted(L.game.unique()); gi = {g: i for i, g in enumerate(games)}; per = np.zeros((len(games), 3)); r = np.random.default_rng(1320)
    for (g, t), x in L.groupby(['game', 'team']):
        x = x.drop_duplicates(['tok', 'root']); n = len(x)
        if n < 3: continue
        y, p, tok = x.y.values, x.p.values, x.tok.values; tot = n * (n - 1) * (n - 2) // 6
        if tot <= 3000: idx = np.array(list(itertools.combinations(range(n), 3))); w = 1.0
        else: idx = np.sort(r.integers(0, n, (9000, 3)), axis=1); idx = idx[(idx[:, 0] < idx[:, 1]) & (idx[:, 1] < idx[:, 2])][:3000]; w = tot / len(idx)
        i, j, k = idx.T; ok = (tok[i] != tok[j]) & (tok[j] != tok[k]) & (tok[i] != tok[k]); i, j, k = i[ok], j[ok], k[ok]
        per[gi[g]] += w * np.array([(y[i] * y[j] * y[k]).sum(), (p[i] * p[j] * p[k]).sum(), len(i)])
    return per
TR = {}
Lp = K[(K.win == 'primary_nov06_27') & (K.ask >= 0.5) & (K.ask <= 0.94)]
for lg in ('nba', 'nhl'):
    per = triples(Lp, HC_PRIMARY, lg); O, E, N = per.T; pk = rng.integers(0, len(per), (B, len(per)))
    Lpair = RES_PRIMARY.get(f'{lg}|ALL|prop-prop|YY|sameteam', {}).get('L_corr')
    bl = O[pk].sum(1) / np.maximum(E[pk].sum(1), 1e-12)
    TR[lg] = dict(n_triples_weighted=int(N.sum()), n_games=int((N > 0).sum()), L_triple=round(float(O.sum() / E.sum()), 3), ci95=[round(float(x), 3) for x in np.percentile(bl, [2.5, 97.5])], pair_lift_YY_sameteam=Lpair, predicted_if_pairwise_multiplicative=round(Lpair ** 3, 3) if Lpair else None)
OUT['B_triples_same_team_YES'] = TR
# ---------------- B2. direct m-leg same-game set lift (no pairwise assumption): NBA, distinct players, ask .50-.94, primary; (i) same-team YES sets, (ii) ANY mixed sets (either team, YES/NO)
def mset(L, hc, m, same_team_yes, cap=2500):
    L = L.copy(); L['p'] = L.ask * L.cell.map(hc).fillna(1.0); games = sorted(L.game.unique()); gi = {g: i for i, g in enumerate(games)}; per = np.zeros((len(games), 3)); r = np.random.default_rng(1322 + m)
    for key, x in L.groupby(['game', 'team'] if same_team_yes else 'game'):
        g = key[0] if isinstance(key, tuple) else key
        if same_team_yes: x = x[(x.side == 'yes')]
        x = x.drop_duplicates(['tok', 'root']); n = len(x)
        if n < m: continue
        y, p, tok = x.y.values, x.p.values, x.tok.values
        idx = np.array([r.choice(n, m, replace=False) for _ in range(cap)]); tk_ = tok[idx]
        ok = np.array([len(set(row)) == m for row in tk_]); idx = idx[ok]
        if len(idx) == 0: continue
        per[gi[g]] += np.array([np.prod(y[idx], axis=1).mean(), np.prod(p[idx], axis=1).mean(), 1.0])
    return per
MS_ = {}; MSD = {}
Lb = Lp[(Lp.league == 'nba') & Lp.family.str.startswith('player_') & Lp.team.notna()]
pk2 = rng.integers(0, Lb.game.nunique(), (B, Lb.game.nunique()))
for mode, sty in (('same_team_YES', True), ('mixed_any_side_any_team', False)):
    for m in (2, 3, 4, 6, 8):
        per = mset(Lb, HC_PRIMARY, m, sty); O, E, N = per.T; ok_ = N > 0
        if ok_.sum() < 10: continue
        pk = rng.integers(0, int(ok_.sum()), (B, int(ok_.sum()))); Oo, Ee = O[ok_], E[ok_]; bl = Oo[pk].sum(1) / np.maximum(Ee[pk].sum(1), 1e-12)
        MSD[f'{mode}|m={m}'] = bl; MS_[f'{mode}|m={m}'] = dict(n_games=int(ok_.sum()), lift_vs_independent_calibrated=round(float(Oo.sum() / Ee.sum()), 3), ci95=[round(float(x), 3) for x in np.percentile(bl, [2.5, 97.5])], mean_joint_hit_obs=float(f'{Oo.mean():.3g}'), mean_joint_indep=float(f'{Ee.mean():.3g}'))
OUT['B2_direct_mset_lift_NBA'] = MS_
# ---------------- tickets
T = pd.DataFrame(json.load(open(os.path.join(H, 'exp73_idea107_legs.json'))))
T['lg'] = T.leg.str.extract(r'^KX(NBA|NHL|NFL|NCAAMB)')[0].str.lower(); T['seg'] = T.leg.str.split('-'); T['gk'] = T.seg.str[1]; T['tok'] = T.seg.str[2]; T['root'] = T.leg.str.rsplit('-', n=1).str[0]
SER = {'KXNBAPTS': 'player_points', 'KXNBA3PT': 'player_threes', 'KXNBAREB': 'player_rebounds', 'KXNBAAST': 'player_assists', 'KXNBAPRA': 'player_points_rebounds_assists', 'KXNHLPTS': 'player_points'}
T['ser'] = T.seg.str[0]; T['fam'] = T.ser.map(SER); T['isprop'] = T.fam.notna()
T['cell'] = T.lg + '|' + T.fam.fillna('') + '|' + T.side
T['hc'] = T.cell.map(HC_PRIMARY).fillna(0.9841)
T['p'] = T.a * T.hc; T['key'] = T.leg + '|' + T.side
def tm(gk, toks):
    code = gk[7:]; return team_map(code, toks)
teams = {}
for (t, g), x in T.groupby(['ticket', 'gk']):
    bm = tm(g, set(x[x.isprop].tok))
    for idx, tok, ip in zip(x.index, x.tok, x.isprop):
        teams[idx] = (bm[1] if tok.startswith(bm[1]) else bm[2] if tok.startswith(bm[2]) else None) if (bm and ip) else None
T['team'] = pd.Series(teams)
TYPES = ['|'.join(k.split('|')) for k in RES_PRIMARY]
def pair_counts(x):
    """within one ticket: counts of pair types (same game, different root)"""
    c = {}
    for g, y_ in x.groupby('gk'):
        if len(y_) < 2: continue
        r = y_.reset_index(drop=True)
        for i, j in itertools.combinations(range(len(r)), 2):
            if r.root[i] == r.root[j]: continue
            if not (r.isprop[i] and r.isprop[j]): c['gl'] = c.get('gl', 0) + 1; continue
            sc = 'YY' if r.side[i] == 'yes' and r.side[j] == 'yes' else 'NN' if r.side[i] == 'no' and r.side[j] == 'no' else 'YN'
            rel = 'sameplayer' if r.tok[i] == r.tok[j] else ('sameteam' if r.team[i] and r.team[i] == r.team[j] else 'oppteam' if r.team[i] and r.team[j] else 'na')
            k = f'{r.lg[i]}|ALL|prop-prop|{sc}|{rel}'; c[k] = c.get(k, 0) + 1
    return c
tk = {}
for t, x in T.groupby('ticket'):
    tk[t] = dict(n=len(x), night=x.night.iloc[0], barred=bool(x.barred.iloc[0]), games=int(x.gk.nunique()), maxcl=int(x.groupby('gk').size().max()), pc=pair_counts(x), p=x.p.values, a=x.a.values, y=x.y.values, keys=x.key.values, nan=bool(x.y.isna().any() or x.a.isna().any()), share_gl=float((~x.isprop).mean()))
tk_sizes = {}
for t_, x_ in T.groupby('ticket'): tk_sizes[t_] = list(x_.groupby('gk').size().values)
# Dec 2 forced tickets (shapes only, unsettled)
D2 = []
for l in open(os.path.join(ROOT, 'data/real_kalshi_combos.jsonl')):
    if not l.strip(): continue
    r = json.loads(l)
    if r.get('source') == 'dec02_hp_forced' and isinstance(r.get('legs'), list) and len(r['legs']) >= 12 and r.get('placed'): D2.append(r)
for r in D2:
    L_ = pd.DataFrame([dict(leg=z['ticker'], side=z['side'], a=z.get('ask_at_place', z['live_ask'])) for z in r['legs']]); L_['seg'] = L_.leg.str.split('-'); L_['gk'] = L_.seg.str[1]; L_['tok'] = L_.seg.str[2]; L_['root'] = L_.leg.str.rsplit('-', n=1).str[0]
    L_['lg'] = L_.leg.str.extract(r'^KX(NBA|NHL|NFL)')[0].str.lower(); L_['isprop'] = L_.seg.str[0].isin(SER); L_['fam'] = L_.seg.str[0].map(SER); L_['cell'] = L_.lg + '|' + L_.fam.fillna('') + '|' + L_.side; L_['p'] = L_.a * L_.cell.map(HC_PRIMARY).fillna(0.9841)
    tt = {}
    for g, x in L_.groupby('gk'):
        bm = tm(g, set(x[x.isprop].tok))
        for idx, tok, ip in zip(x.index, x.tok, x.isprop): tt[idx] = (bm[1] if tok.startswith(bm[1]) else bm[2] if tok.startswith(bm[2]) else None) if (bm and ip) else None
    L_['team'] = pd.Series(tt)
    tk_sizes_d2 = tk_sizes.setdefault('DEC02_' + r['tag'], list(L_.groupby('gk').size().values))
    tk['DEC02_' + r['tag']] = dict(n=len(L_), night='2026-12-02', barred=False, games=int(L_.gk.nunique()), maxcl=int(L_.groupby('gk').size().max()), pc=pair_counts(L_), p=L_.p.values, a=L_.a.values, y=np.array([np.nan] * len(L_)), keys=None, nan=True, share_gl=float((~L_.isprop).mean()))
OUT['C_ticket_inputs'] = dict(n_tickets_exp73=int(T.ticket.nunique()), n_tickets_dec02_forced_shapes=len({r['tag'] for r in D2}), dec02_tags=sorted({r['tag'] for r in D2}))
# ratio c/b per ticket for each bootstrap draw
types = sorted({k for v in tk.values() for k in v['pc'] if k != 'gl'}); drawL = {t: DR_PRIMARY.get(t) for t in types}
missing = [t for t in types if drawL[t] is None]
lnL = np.zeros((len(types), B))
for ti, t in enumerate(types):
    if drawL[t] is not None: lnL[ti] = np.log(np.clip(drawL[t], 0.3, 3))
def ln_ratio(v): return np.array([v['pc'].get(t, 0) for t in types]) @ lnL      # (B,)
bucket = lambda n: '15-17' if 15 <= n <= 17 else '18-24' if 18 <= n <= 24 else '25-34' if 25 <= n <= 34 else '35-50' if 35 <= n <= 50 else None
rows = []
for t, v in tk.items():
    b = bucket(v['n'])
    if b: rows.append((t, b, v, ln_ratio(v)))
C = {}
HB = 0.9841
for b in ('15-17', '18-24', '25-34', '35-50'):
    rr = [r for r in rows if r[1] == b]
    if not rr: continue
    lr = np.array([r[3] for r in rr]); per_t_med = np.exp(np.median(lr, axis=1)); draw_mean = np.exp(lr.mean(0))
    pairs = [sum(v for k, v in r[2]['pc'].items() if k != 'gl') for r in rr]; gl = [r[2]['pc'].get('gl', 0) for r in rr]
    C[b] = dict(n_tickets=len(rr), leg_range=[int(min(r[2]['n'] for r in rr)), int(max(r[2]['n'] for r in rr))], mean_legs_per_game=round(float(np.mean([r[2]['n'] / r[2]['games'] for r in rr])), 2), mean_max_cluster=round(float(np.mean([r[2]['maxcl'] for r in rr])), 2),
                mean_prop_prop_pairs=round(float(np.mean(pairs)), 1), mean_gameline_pairs_unmodelled=round(float(np.mean(gl)), 1), share_gameline_legs=round(float(np.mean([r[2]['share_gl'] for r in rr])), 3),
                ratio_c_over_b_mean_over_tickets=round(float(np.median(draw_mean)), 3), ratio_ci95_lift_bootstrap=[round(float(x), 3) for x in np.percentile(draw_mean, [2.5, 97.5])],
                ratio_point_per_ticket_min_max=[round(float(per_t_med.min()), 3), round(float(per_t_med.max()), 3)],
                ratio_c_over_a=f'= ratio_c_over_b x h^n  (a: no haircut)', joint_b_over_a_at_h_pool_9841=round(float(np.mean([HB ** r[2]['n'] for r in rr])), 3))
OUT['C_ratio_c_over_b_by_leg_bucket'] = C
OUT['C_types_without_bootstrap_draws_treated_as_L1'] = missing
# by cluster mix: max cluster size
mix = {}
for lab, cond in (('max_cluster<=3', lambda v: v['maxcl'] <= 3), ('max_cluster4-6', lambda v: 4 <= v['maxcl'] <= 6), ('max_cluster>=7', lambda v: v['maxcl'] >= 7)):
    rr = [r for r in rows if cond(r[2])]
    if rr:
        lr = np.array([r[3] for r in rr]); dm = np.exp(lr.mean(0)); mix[lab] = dict(n_tickets=len(rr), mean_legs=round(float(np.mean([r[2]['n'] for r in rr])), 1), ratio=round(float(np.median(dm)), 3), ci95=[round(float(x), 3) for x in np.percentile(dm, [2.5, 97.5])])
OUT['C_ratio_by_cluster_mix'] = mix
# (c') direct cluster-size lifts (mixed any-side/any-team m-set lifts, no pairwise assumption); m>8 mapped to m=8 (flat; unsupported beyond), m=5,7 -> next lower measured m
def mlift(m, b):
    mm = 1 if m < 2 else 2 if m == 2 else 3 if m == 3 else 4 if m in (4, 5) else 6 if m in (6, 7) else 8
    return 1.0 if mm == 1 else MSD[f'mixed_any_side_any_team|m={mm}'][b]
cd = {}
for b_, rrs in (('15-17', [r for r in rows if r[1] == '15-17']), ('18-24', [r for r in rows if r[1] == '18-24']), ('25-34', [r for r in rows if r[1] == '25-34']), ('35-50', [r for r in rows if r[1] == '35-50'])):
    if not rrs: continue
    sizes = [T_g for r in rrs for T_g in [tk_sizes[r[0]]]] if False else None
    rat = np.ones((len(rrs), B))
    for ri, r in enumerate(rrs):
        for m in tk_sizes.get(r[0], []):
            if m >= 2: rat[ri] = rat[ri] * np.array(MSD[f"mixed_any_side_any_team|m={2 if m == 2 else 3 if m == 3 else 4 if m in (4, 5) else 6 if m in (6, 7) else 8}"])
    dm = rat.mean(0); cd[b_] = dict(n_tickets=len(rrs), ratio_direct_mset=round(float(np.median(dm)), 3), ci95=[round(float(x), 3) for x in np.percentile(dm, [2.5, 97.5])], per_ticket_min_max_at_median_draw=[round(float(np.median(rat, axis=1).min()), 3), round(float(np.median(rat, axis=1).max()), 3)])
OUT['C_ratio_direct_mset_by_leg_bucket'] = cd
# decomposition of the pairwise ln-ratio by pair type (median lifts)
dec = {}
for b_ in ('15-17', '18-24', '25-34', '35-50'):
    rrs = [r for r in rows if r[1] == b_]
    if not rrs: continue
    tot = {}
    for r in rrs:
        for k, c in r[2]['pc'].items():
            if k != 'gl': tot[k] = tot.get(k, 0) + c * math.log(max(1e-9, float(np.median(drawL[k])))) / len(rrs)
    dec[b_] = {k: round(v, 3) for k, v in sorted(tot.items(), key=lambda kv: -abs(kv[1]))[:5]}
OUT['C_pairwise_ln_ratio_top_contributors_per_ticket'] = dec
# EV: EV_b = PCT x prod(p)/prod(a) ... report ratio only plus illustrative EV_b(PCT .66 at 50-500x): EV = .66*h^n, EV_c = EV_b*ratio
OUT['C_EV_illustration_PCT0p66'] = {str(n): dict(EV_b=round(0.66 * HB ** n, 3)) for n in (15, 20, 30, 40)}
# ---------------- D. overdispersion on settled tickets
S = {t: v for t, v in tk.items() if not v['nan'] and not str(t).startswith('DEC02') and v['n'] >= 3}
def D_test(tickets, h_label, pfun, Bs=5000, tag=''):
    keys = sorted({k for t in tickets for k in S[t]['keys']}); ki = {k: i for i, k in enumerate(keys)}
    pu = np.zeros(len(keys)); yu = np.zeros(len(keys))
    for t in tickets:
        for k, p_, y_ in zip(S[t]['keys'], pfun(S[t]), S[t]['y']): pu[ki[k]] = p_; yu[ki[k]] = y_
    import scipy.sparse as sp
    rows_, cols_ = [], []
    for ti, t in enumerate(tickets):
        for k in S[t]['keys']: rows_.append(ti); cols_.append(ki[k])
    M = sp.csr_matrix((np.ones(len(rows_)), (rows_, cols_)), shape=(len(tickets), len(keys)))
    E = M @ pu; V = M @ (pu * (1 - pu)); H_ = M @ yu; D_obs = float(((H_ - E) ** 2).sum() / V.sum())
    r = np.random.default_rng(1321); Ysim = (r.random((Bs, len(keys))) < pu).astype(float); Hs = (M @ Ysim.T).T; Ds = ((Hs - E) ** 2).sum(1) / V.sum()
    # model (c) predicted variance
    Vc = V.copy()
    for ti, t in enumerate(tickets):
        pcs = S[t]['pc']; 
    return dict(n_tickets=len(tickets), n_legs=int(sum(S[t]['n'] for t in tickets)), D_obs=round(D_obs, 3), null_5_95=[round(float(x), 3) for x in np.percentile(Ds, [5, 95])], p_one_sided=round(float((Ds >= D_obs).mean()), 4), obs_total_hits=int(H_.sum()), exp_total_hits=round(float(E.sum()), 1),
                obs_all_hit_tickets=int(sum(1 for t in tickets if S[t]['y'].sum() == S[t]['n'])), exp_all_hit_tickets_indep=round(float(sum(np.prod(pfun(S[t])) for t in tickets)), 3), pred_all_hit_tickets_indep_at_ask=round(float(sum(np.prod(S[t]['a']) for t in tickets)), 3))
def wsel(lo, hi, extra=lambda v: True): return [t for t, v in S.items() if v['night'] >= lo and v['night'] <= hi and extra(v)]
DD = {}
pf_h = lambda v: v['p']; pf_ask = lambda v: v['a']
for lab, ts in (('ALL_92_tickets_all_nights', list(S)), ('2026-10-21..11-27 (primary window incl. pre-Nov6)', wsel('2026-10-21', '2026-11-27')), ('primary_nov06_27', wsel('2026-11-06', '2026-11-27')),
                ('barred_nov28_29', wsel('2026-11-28', '2026-11-29')), ('n_legs>=10', [t for t, v in S.items() if v['n'] >= 10 and v['night'] <= '2026-11-27']), ('n_legs>=15', [t for t, v in S.items() if v['n'] >= 15 and v['night'] <= '2026-11-27'])):
    if len(ts) >= 5:
        d_ = D_test(ts, 'cal', pf_h); d_['holdout_line'] = holdout_line([S[t]['night'] for t in ts], [S[t]['games'] for t in ts], lab); d_['null_at_ask_not_haircut'] = D_test(ts, 'ask', pf_ask)
        DD[lab] = d_
OUT['D_overdispersion_settled_tickets'] = DD
# predicted D under model (c): Var_c / Var_b using median pair lifts
Lmed = {t: float(np.median(drawL[t])) if drawL[t] is not None else 1.0 for t in types}
def predD(ts):
    num = den = 0.0
    for t in ts:
        v = S[t]; p = v['p']; Vb = (p * (1 - p)).sum(); add = 0.0
        # pairs: need per-pair p products -> approximate with mean p^2 per pair
        mp = float(p.mean()); add = 2 * sum(c * mp * mp * (Lmed.get(k, 1.0) - 1) for k, c in v['pc'].items() if k != 'gl')
        num += Vb + add; den += Vb
    return round(num / den, 3)
OUT['D_predicted_D_under_pairwise_model_c'] = {lab: predD([t for t in S if t in set(ts_)]) for lab, ts_ in (('primary_nov06_27', wsel('2026-11-06', '2026-11-27')), ('n_legs>=10_to_nov27', [t for t, v in S.items() if v['n'] >= 10 and v['night'] <= '2026-11-27']))}
OUT['holdout_line_pairs'] = PR['ask_050_094|primary_nov06_27']['windows']
json.dump(OUT, open(os.path.join(H, 'exp132_samegame_corr_results.json'), 'w'), indent=1, default=str)
for k in ('saturated_rows_excluded', 'team_parse_coverage_props', 'B_triples_same_team_YES', 'B2_direct_mset_lift_NBA', 'C_ticket_inputs', 'C_ratio_c_over_b_by_leg_bucket', 'C_ratio_by_cluster_mix', 'C_ratio_direct_mset_by_leg_bucket', 'C_pairwise_ln_ratio_top_contributors_per_ticket', 'C_types_without_bootstrap_draws_treated_as_L1', 'D_overdispersion_settled_tickets', 'D_predicted_D_under_pairwise_model_c'): print(k, json.dumps(OUT[k], default=str)[:4000]); print()
