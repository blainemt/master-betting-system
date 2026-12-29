#!/usr/bin/env python3
"""Exp 150 = Blaine 10:39 PM PT Dec 2: the 80% floor is a placeholder; let data choose the leg-selection rule.  PAPER, offline.
Candidates: calibrated p (cal_p), raw model p, gap (cal_p - ask), ask window, bid-ask spread, sport, family, side, threshold rung; and every pair (max 2 vars).
Chronology: (1) ROLLING ORIGIN (primary): for each eval day d (>= 7 prior training days, barred Nov 28-29 never used to train or evaluate), pick the cutoff of
each variable(-pair) family that maximised mean fee-adjusted r on all days < d (constraint below), apply it to day d; OOS = union of those picks.
(2) SIMPLE SPLIT (shown): choose on EARLY Nov 6-16 only, evaluate on LATE Nov 17-27 (+ forward Nov 30+ where data exist).
Constraints (two variants, both counted): 'n150' = >=150 training legs on >=5 days; 'v60' = >=60 selected legs per training day (supports 60-leg tickets).
Universes: A = k_legs (U2; model-covered props NBA/NHL/NFL, saturated rows dropped, Nov 6-29), spread joined from U1 S-2h candle on (ticker, side) where present;
B = U1 (public S-2h candles: NBA/NHL props + periods, Nov 6-Dec 1, binary only; no model p).
Score: r = (y - a - 0.07a(1-a))*100, game-clustered bootstrap 95% CI, n/games/days, IDEA-56 n_days<14 = TOO SHORT; tickets: per OOS night one leg per player
(highest ask), all N-subsets (elementary symmetric polynomials): all-hit rate, ask product, realized EV per $1 = h*mean(prod y/a) - 1, h = 0.9841, N=15/30/60.
Baselines on the same OOS days: no filter; Blaine default cal_p >= 0.80 (A) / ask >= 0.80 (B, no model).  Difference CI: paired game bootstrap.
Multiple testing: m = 4,746 (after Exp 149) + every cutoff tried here (per universe x constraint); Holm and BH on OOS one-sided p (unknown p padded as 1).
PROMOTION: OOS r CI lo > 0 AND n_days >= 14 AND Holm or BH < .05; else (if none positive) beats the 80% default with diff CI lo > 0, corrected.  Else nothing passes."""
import os, sys, json, math, zlib, hashlib, itertools, numpy as np, pandas as pd
import leg_selection_grid as G
H = os.path.dirname(os.path.abspath(__file__)); M_PREV = 4746; HC = 0.9841; B = 2000
U1, _ = G.load_u1(); U1 = U1[U1.binary & (U1.win != 'pre')].copy()
U2 = G.load_u2(); U2 = U2[~U2.sat & U2.win.isin(['early', 'late', 'barred'])].copy()
sp = U1[['ticker', 'side', 'spread']].drop_duplicates(['ticker', 'side']); U2 = U2.drop(columns=['spread']).merge(sp, on=['ticker', 'side'], how='left')
U2['gap'] = U2.cal_p - U2.a
# rung position within (event[+team] or event-player) x side by ask, 0 = highest ask (safest)
U1['key'] = U1.ticker.str.rsplit('-', n=1).str[0] + '|' + U1.ticker.str.rsplit('-', n=1).str[1].str.replace(r'[\d.]+', '', regex=True)
U1['rk'] = U1.groupby(['key', 'side', 'day']).a.rank(ascending=False, method='first') - 1
U2['rk'] = U2.rung_rank
def masks(D, univ):
    C = {}
    def add(var, lab, m): C[(var, lab)] = np.asarray(m, bool)
    if univ == 'A':
        for c in np.arange(.50, .96, .05): add('cal_p', f'>={c:.2f}', D.cal_p.values >= c - 1e-9)
        for c in np.arange(.50, .96, .05): add('raw_p', f'>={c:.2f}', D.model_p.values >= c - 1e-9)
        for g in (-.10, -.05, -.02, 0, .02, .05, .10): add('gap', f'>={g:+.2f}', D.gap.values >= g - 1e-9)
    for lo in (.05, .30, .45, .60, .70, .80, .85, .90):
        for hi in (.70, .80, .85, .90, .95, .99):
            if hi > lo: add('ask', f'[{lo:.2f},{hi:.2f})', (D.a.values >= lo) & (D.a.values < hi + (1e-9 if hi == .99 else 0)))
    for s in (.01, .02, .03, .05): add('spread', f'<={s:.2f}', D.spread.values <= s + 1e-9)
    for v in sorted(D.lg.unique()): add('sport', v, D.lg.values == v)
    for v in sorted(D.fam.unique()):
        if (D.fam == v).sum() >= 300: add('family', v, D.fam.values == v)
    for v in ('yes', 'no'): add('side', v, D.side.values == v)
    for k in (0, 1, 2, 3): add('rung', f'<={k}', D.rk.values <= k)
    for k in (1, 2, 3, 4): add('rung', f'>={k}', D.rk.values >= k)
    if univ == 'B':
        for v in ('props', 'period'): add('block', v, D.blk.values == v)
    return C
def families(C):
    vars_ = sorted({v for v, _ in C}); F = {}
    for v in vars_: F[(v,)] = [((v, l),) for (vv, l) in C if vv == v]
    for v1, v2 in itertools.combinations(vars_, 2):
        F[(v1, v2)] = [((v1, l1), (v2, l2)) for (a, l1) in C if a == v1 for (b, l2) in C if b == v2]
    return F
def cmask(C, cand): m = C[cand[0]].copy(); [m.__iand__(C[c]) for c in cand[1:]]; return m
def run(D, univ, seed_tag):
    D = D.reset_index(drop=True); days = sorted(D.day.unique()); di = D.day.map({d: i for i, d in enumerate(days)}).values; nd = len(days)
    trainable = np.array([D.win[D.day == d].iloc[0] in ('early', 'late') for d in days]); evalable = np.array([D.win[D.day == d].iloc[0] in ('early', 'late', 'forward') for d in days])
    r = D.r.values; C = masks(D, univ); F = families(C)
    # per-candidate per-day sums
    AGG = {}
    for fam, cands in F.items():
        for cand in cands:
            m = cmask(C, cand)
            if m.sum() < 50: continue
            AGG[cand] = (np.bincount(di[m], weights=r[m], minlength=nd), np.bincount(di[m], minlength=nd).astype(float))
    m_tried = len(AGG)
    def choose(cands, train_days, cons):
        best = None
        for cand in cands:
            if cand not in AGG: continue
            s, n = AGG[cand]; tn = n[train_days]; N = tn.sum(); nd_ = (tn > 0).sum()
            if cons == 'n150' and (N < 150 or nd_ < 5): continue
            if cons == 'v60' and (len(tn) == 0 or N / len(tn) < 60): continue
            v = s[train_days].sum() / N
            if best is None or v > best[0]: best = (v, cand)
        return best
    res = {}
    for first, cons in itertools.product(FIRSTS[univ], ('n150', 'v60')):
        for fam, cands in F.items():
            picks = []; sel = np.zeros(len(D), bool)
            for i in range(nd):
                if not evalable[i]: continue
                tr = np.where(trainable[:i])[0]
                if len(tr) < first: continue
                b = choose(cands, tr, cons)
                if b is None: continue
                picks.append((days[i], ' & '.join(f'{v} {l}' for v, l in b[1]), round(b[0], 2))); sel |= cmask(C, b[1]) & (di == i)
            # simple split
            e_days = np.where(trainable & (D.groupby('day').win.first().reindex(days).values == 'early'))[0]
            b = choose(cands, e_days, cons); ss = None
            if b is not None:
                mm = cmask(C, b[1]); lt = D[mm & D.win.isin(['late']).values]; fw = D[mm & (D.win == 'forward').values]
                ss = dict(cut=' & '.join(f'{v} {l}' for v, l in b[1]), train_r=round(b[0], 2), late=G.wstats(lt, f'E150|{univ}|{cons}|{fam}|ss_late'), forward=G.wstats(fw, f'E150|{univ}|{cons}|{fam}|ss_fwd'))
            res[(first, cons, fam)] = dict(sel=sel, picks=picks, ss=ss)
    return D, res, m_tried, C, di, days
def game_boot_diff(D, s1, s2, cid):
    g = D.gm.values; ug, gi = np.unique(g, return_inverse=True); G_ = len(ug)
    def gs(m): return np.bincount(gi[m], weights=D.r.values[m], minlength=G_), np.bincount(gi[m], minlength=G_).astype(float)
    a1, n1 = gs(s1); a2, n2 = gs(s2); k = np.random.default_rng(zlib.crc32(cid.encode())).integers(0, G_, (B, G_))
    d = a1[k].sum(1) / np.maximum(n1[k].sum(1), 1) - a2[k].sum(1) / np.maximum(n2[k].sum(1), 1)
    return round(float(a1.sum() / n1.sum() - a2.sum() / n2.sum()), 2), [round(float(q), 2) for q in np.percentile(d, [2.5, 97.5])], float((d <= 0).mean())
def tickets(x):
    out = {}
    x = x.sort_values('a', ascending=False).drop_duplicates(['day', 'player'])
    for n in (15, 30, 60):
        J = []; P = []; E = []
        for d, g in x.groupby('day'):
            if len(g) < n: continue
            v = G.esym([g.y.values.astype(float), g.a.values, g.y.values / g.a.values], n); J.append(v[0]); P.append(v[1]); E.append(HC * v[2] - 1)
        if not J: out[n] = dict(nights=0); continue
        hit = x.y.mean(); ask = x.a.mean()
        out[n] = dict(nights=len(J), all_hit=float(np.mean(J)), ask_product=float(np.mean(P)), ev_per_dollar_realized=float(np.mean(E)), ev_per_dollar_rho=float(HC * (hit / ask) ** n - 1))
    return out
FIRSTS = {'A': (7, 4), 'B': (7,)}  # min training days before the first OOS day; A also run at 4 (k_legs has only 7 early days, so 7 caps OOS at 11 days)
OUT = {}; m_add = 0; allp = []
for univ, D0 in (('A', U2), ('B', U1)):
    D, res, m_tried, C, di, days = run(D0, univ, univ); m_add += 2 * len(FIRSTS[univ]) * m_tried
    rows = {}; oosd = {}; base_by_first = {}
    for first in FIRSTS[univ]:
        oos_days = sorted({p[0] for k, v in res.items() if k[0] == first for p in v['picks']}); oosd[first] = oos_days
        oos = D.day.isin(oos_days).values; BASE = {}
        BASE['no filter'] = oos.copy()
        if univ == 'A': BASE['80% default cal_p>=0.80'] = oos & (D.cal_p.values >= .80)
        BASE['ask>=0.80'] = oos & (D.a.values >= .80)
        if univ == 'A': BASE['min(cal,ask)>=0.80 (AND)'] = oos & (D.cal_p.values >= .80) & (D.a.values >= .80)
        for k, m in BASE.items(): rows[f'BASE|first{first}|' + k] = dict(kind='baseline', oos=G.wstats(D[m], f'E150|{univ}|base|first{first}|{k}'), tickets=tickets(D[m]))
        base_by_first[first] = BASE
    for (first, cons, fam), v in res.items():
        base = base_by_first[first]; x = D[v['sel']]
        if len(x) == 0: continue
        cid = f'E150|{univ}|first{first}|{cons}|{"x".join(fam)}'; st = G.wstats(x, cid)
        o = dict(kind='rule', constraint=cons, vars=list(fam), oos=st, picks_last=v['picks'][-3:], n_distinct_cuts=len({p[1] for p in v['picks']}), simple_split=v['ss'])
        ref = base['80% default cal_p>=0.80'] if univ == 'A' else base['ask>=0.80']
        o['diff_vs_80'] = game_boot_diff(D, v['sel'], ref, cid + '|d80'); o['diff_vs_nofilter'] = game_boot_diff(D, v['sel'], base['no filter'], cid + '|d0')
        o['tickets'] = tickets(x) if len(x) else {}; rows[cid] = o
        if st.get('p_one_sided') is not None: allp.append(st['p_one_sided'])
        if o['diff_vs_80'][2] is not None: allp.append(max(o['diff_vs_80'][2], 1 / B))
    OUT[univ] = dict(n_rows=len(D), oos_days=oosd, n_oos_days={k: len(v) for k, v in oosd.items()}, m_tried_cutoffs_per_constraint=m_tried, rows=rows, D=D, res=res)
M = M_PREV + m_add; allp_s = np.sort(np.array(allp)); 
gr = pd.read_csv(os.path.join(H, 'leg_selection_grid_cells.csv')); allp_s = np.sort(np.concatenate([allp_s, gr.p_late.dropna().values]))
def bh(p): k = np.searchsorted(allp_s, p, side='right'); return min(1.0, p * M / max(k, 1))
def holm(p): k = np.searchsorted(allp_s, p, side='left'); return min(1.0, p * (M - k))
passed = []; summ = {}
for univ, U in OUT.items():
    tops = []
    for cid, o in U['rows'].items():
        st = o['oos']
        if o['kind'] == 'rule':
            p = st.get('p_one_sided'); o['holm'] = holm(p) if p is not None else None; o['q_BH'] = bh(p) if p is not None else None
            pd80 = max(o['diff_vs_80'][2], 1 / B); o['diff80_holm'] = holm(pd80); o['diff80_q_BH'] = bh(pd80)
            ci = st.get('ci') or [None, None]
            o['pass_primary'] = bool(ci[0] is not None and ci[0] > 0 and st['n_days'] >= 14 and (o['holm'] < .05 or o['q_BH'] < .05))
            o['pass_vs80'] = bool(o['diff_vs_80'][1][0] > 0 and st['n_days'] >= 14 and (o['diff80_holm'] < .05 or o['diff80_q_BH'] < .05))
            if o['pass_primary'] or o['pass_vs80']: passed.append((univ, cid))
            tops.append((st.get('r', -99), cid))
    U['ranking'] = [c for _, c in sorted(tops, reverse=True)]
for univ in OUT: OUT[univ].pop('D'); OUT[univ].pop('res')
for univ in OUT:
    for k in [c for c in OUT[univ]['rows'] if c.startswith('E150') and 'tickets' not in OUT[univ]['rows'][c]]:
        pass
json.dump(dict(exp=150, m_prev=M_PREV, m_added=m_add, m_total=M, passed=passed, universes=OUT), open(os.path.join(H, 'exp150_selection_search_results.json'), 'w'), indent=1, default=str)
print('m_added', m_add, 'M', M, 'passed', passed)
for univ, U in OUT.items():
    print('==', univ, 'OOS days', U['n_oos_days'])
    for k, o in U['rows'].items():
        if o['kind'] == 'baseline': s = o['oos']; t = o['tickets']; print(f"  {k:48s} n {s['n']} g {s['n_games']} d {s['n_days']} hit {s['hit']} ask {s['ask']} r {s['r']} {s.get('ci')} | EV/$ 15/30/60: " + ' '.join(f"{t[n].get('ev_per_dollar_realized', float('nan')):+.3f}({t[n]['nights']})" for n in (15, 30, 60)))
    for cid in U['ranking'][:15]:
        o = U['rows'][cid]; s = o['oos']
        print(f"  {cid[5:]:40s} n {s['n']} g {s['n_games']} d {s['n_days']} r {s['r']} {s.get('ci')} p {s.get('p_one_sided') or 1:.3g} holm {o['holm'] or 1:.2g} q {o['q_BH'] or 1:.2g} | d80 {o['diff_vs_80'][0]} {o['diff_vs_80'][1]} | cuts {o['n_distinct_cuts']} last {o['picks_last'][-1][1] if o['picks_last'] else ''} | EV/$ " + ' '.join(f"{o['tickets'][n].get('ev_per_dollar_realized', float('nan')):+.3f}({o['tickets'][n]['nights']})" for n in (15, 30, 60) if n in o['tickets']))
