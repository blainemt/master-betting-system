#!/usr/bin/env python3
"""Exp 153 = IDEA-2026-12-02-185 pair-packing (+ IDEA-203 YES pairs, IDEA-204 NNN triples). PAPER / READ-ONLY / OFFLINE.
k_legs (research/mass_search/data/k_legs.parquet), NBA, saturated model rows excluded (Exp 144 loader). NOTE k_legs asks cap at .90.
Declared before computing:
 * Player key = event segment + ticker segment 2 (e.g. 26NOV11DENMEM|DENNJOKIC15). Families PTS/REB/AST/3PT (PRA excluded primary,
   included as sensitivity). One rung per (day, player, family, side): the rung whose ask is closest to the band centre (deterministic).
 * Pair = two different families, same player, same side (never YES+NO). R_pair = sum(y1*y2)/sum(a1*a2). Singles (ask-matched: the
   SAME legs that form pairs) R_1 = sum(y)/sum(a). Relative pair lift L = R_pair / R_1^2 (= same-player correlation net of haircut).
 * Ticket of 2k legs: pair-packed ratio-to-ask-product = R_pair^k; one-per-player = R_1^(2k); relative = L^k (cross-player independence,
   Exp 132 same-team ~1.00). Report k = 9 (18 legs) and k = 5.
 * Game-clustered bootstrap B=2000 seed 185. Windows: PRIMARY Nov 6-27; EARLY Nov 6-16; LATE Nov 17-27 (IDEA-56, 11 days -> TOO SHORT);
   BARRED Nov 28-29 show-only.
 * Bar (IDEA-185): 18-leg relative ratio >= 1.10 with 95% lower bound > 1.0 in PRIMARY; for a LEAD also LATE >= 1.0 lower bound and
   n_days >= 14 (cannot be met by LATE alone).
 * Maker side: 550-fill book (exp147_ticket_legs.json): same-player pair share vs after-fee PCT, night-clustered.
"""
import os, sys, json, math, collections, itertools
import numpy as np, pandas as pd
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import importlib.util
spec = importlib.util.spec_from_file_location('e144', os.path.join(H, 'exp144_model_floor_75_vs_80.py')); e144 = importlib.util.module_from_spec(spec)
src = open(os.path.join(H, 'exp144_model_floor_75_vs_80.py')).read(); cut = src.index('def gstats')
exec(compile(src[:cut], 'e144_loader', 'exec'), e144.__dict__)
K = e144.load()
K = K[K.league == 'nba'].copy()
K['seg'] = K.ticker.str.split('-').str[1]; K['pl'] = K.seg + '|' + K.ticker.str.split('-').str[2]
FAM4 = ['player_points', 'player_rebounds', 'player_assists', 'player_threes']
rng = np.random.default_rng(185); B = 2000; M = {'n': 0}
def win(d): return 'BARRED' if d in ('2026-11-28', '2026-11-29') else ('EARLY' if d <= '2026-11-16' else 'LATE')
def pick(side, lo, hi, fams):
    x = K[(K.side == side) & (K.ask >= lo) & (K.ask <= hi) & K.family.isin(fams)].copy()
    c = (lo + hi) / 2; x['dist'] = (x.ask - c).abs()
    x = x.sort_values(['dist', 'ticker']).drop_duplicates(['day', 'pl', 'family', 'side'])
    return x
def groups(x, size):
    rows = []
    for (day, pl), g in x.groupby(['day', 'pl']):
        if g.family.nunique() < size: continue
        for combo in itertools.combinations(g.itertuples(), size):
            rows.append(dict(day=day, game=combo[0].game, y=float(np.prod([c.y for c in combo])), a=float(np.prod([c.ask for c in combo])),
                             legs=[(c.y, c.ask) for c in combo]))
    return rows
def stat(rows, size):
    yp = sum(r['y'] for r in rows); ap = sum(r['a'] for r in rows)
    ys = sum(l[0] for r in rows for l in r['legs']); as_ = sum(l[1] for r in rows for l in r['legs'])
    Rp = yp / ap; R1 = ys / as_; return Rp, R1, Rp / R1 ** size
def boot(rows, size):
    g = collections.defaultdict(list)
    for r in rows: g[r['game']].append(r)
    ks = list(g); out = []
    for _ in range(B):
        s = [r for i in rng.integers(0, len(ks), len(ks)) for r in g[ks[i]]]
        try: out.append(stat(s, size))
        except ZeroDivisionError: pass
    return np.array(out)
def ci(v): return [round(float(np.percentile(v, 2.5)), 4), round(float(np.percentile(v, 97.5)), 4)]
def i56(rows):
    ds = sorted(set(r['day'] for r in rows)); return dict(date_min=ds[0] if ds else None, date_max=ds[-1] if ds else None, n_days=len(ds),
                                                         n_games=len(set(r['game'] for r in rows)), TOO_SHORT=len(ds) < 14)
def run(name, side, lo, hi, fams, size, ks=(5, 9)):
    x = pick(side, lo, hi, fams); allrows = groups(x, size); out = {}
    for w in ('PRIMARY', 'EARLY', 'LATE', 'BARRED'):
        rows = [r for r in allrows if (win(r['day']) != 'BARRED') == (w != 'BARRED') and (w in ('PRIMARY', 'BARRED') or win(r['day']) == w)]
        if len(rows) < 30: out[w] = dict(n=len(rows), note='too few'); continue
        Rp, R1, L = stat(rows, size); bv = boot(rows, size); M['n'] += 1
        row = dict(n_groups=len(rows), **i56(rows), R_group=round(Rp, 4), R_group_ci=ci(bv[:, 0]), R_single=round(R1, 4), R_single_ci=ci(bv[:, 1]),
                   lift=round(L, 4), lift_ci=ci(bv[:, 2]), mean_ask=round(float(np.mean([l[1] for r in rows for l in r['legs']])), 4))
        for k in ks:
            per = 2 if size == 2 else 3
            nlegs = per * k
            rel = bv[:, 2] ** k
            row[f'{nlegs}leg'] = dict(groups=k, packed_vs_askprod=round(Rp ** k, 4), packed_ci=ci(bv[:, 0] ** k), one_per_player_vs_askprod=round(R1 ** nlegs, 4),
                                      single_ci=ci(bv[:, 1] ** nlegs), relative=round(L ** k, 4), relative_ci=ci(rel), p_rel_le_1=round(float(np.mean(rel <= 1)), 4))
        out[w] = row
    return out
RES = collections.OrderedDict()
RES['IDEA185_NO_.80-.90_fam4_pairs'] = run('no', 'no', 0.80, 0.90, FAM4, 2)
RES['IDEA185_NO_.75-.90_fam4_pairs'] = run('no', 'no', 0.75, 0.90, FAM4, 2)
RES['IDEA185_NO_.80-.90_withPRA_pairs_sens'] = run('no', 'no', 0.80, 0.90, FAM4 + ['player_points_rebounds_assists'], 2)
RES['IDEA185_YES_.75-.90_fam4_pairs'] = run('yes', 'yes', 0.75, 0.90, FAM4, 2)
RES['IDEA203_YES_.55-.75_fam4_pairs'] = run('yes', 'yes', 0.55, 0.75, FAM4, 2, ks=(3, 5, 8))
RES['IDEA204_NNN_PTS_REB_AST_.75-.90'] = run('no', 'no', 0.75, 0.90, ['player_points', 'player_rebounds', 'player_assists'], 3, ks=(3, 6))
RES['IDEA204_NNN_PTS_REB_AST_.80-.90'] = run('no', 'no', 0.80, 0.90, ['player_points', 'player_rebounds', 'player_assists'], 3, ks=(3, 6))
# availability: how many packable players per night (NO .80-.90, fam4)
x = pick('no', 0.80, 0.90, FAM4); x = x[x.day <= '2026-11-27']
pp = x.groupby(['day', 'pl']).family.nunique().reset_index(); av = pp[pp.family >= 2].groupby('day').size()
RES['availability_NO_.80-.90_players_with_2fam_per_night'] = dict(median=float(av.median()), min=int(av.min()), max=int(av.max()), nights=int(len(av)))
# ---- maker side on the 550-fill book: does the after-fee PCT react to same-player pairs?
D = json.load(open(os.path.join(H, 'exp147_ticket_legs.json')))
PROP = ('KXNBAPTS', 'KXNBAREB', 'KXNBAAST', 'KXNBA3PT', 'KXNBAPRA', 'KXNBASTL', 'KXNBABLK', 'KXNHLPTS', 'KXNHLGOAL', 'KXNHLAST', 'KXNHLSAVE')
P = [t for t in D if t['barred'] is False and len(t['legs']) >= 2 and all(L['ask'] for L in t['legs']) and all(L['v'] is not None for L in t['legs'])]
for t in P:
    t['n'] = len(t['legs']); t['pa'] = math.prod(L['ask'] for L in t['legs']); t['lpct'] = math.log(t['pa'] / t['p_fill']); t['lp'] = -math.log(t['pa'])
    pk = collections.Counter()
    for L in t['legs']:
        s = L['leg'].split('-')
        if s[0] in PROP and len(s) >= 3: pk[(s[1], s[2], L['side'])] += 1
    t['sp_pairs'] = sum(c * (c - 1) // 2 for c in pk.values()); t['sp_frac'] = sum(c for c in pk.values() if c >= 2) / t['n']
    gk = collections.Counter(L['leg'].split('-')[1] for L in t['legs']); t['sg_frac'] = sum(c for c in gk.values() if c >= 2) / t['n']
def fit(ts):
    X = np.array([[1, t['lp'], t['n'], t['sg_frac'], t['sp_frac']] for t in ts], float); y = np.array([t['lpct'] for t in ts])
    return np.linalg.lstsq(X, y, rcond=None)[0]
c = fit(P); g = collections.defaultdict(list)
for t in P: g[t['night']].append(t)
ks = list(g); bb = np.array([fit([t for i in rng.integers(0, len(ks), len(ks)) for t in g[ks[i]]]) for _ in range(B)]); M['n'] += 1
ns = sorted(g)
RES['maker_book_same_player'] = dict(n_tickets=len(P), n_with_sp_pair=sum(t['sp_pairs'] > 0 for t in P), date_min=ns[0], date_max=ns[-1], n_days=len(ns),
    model='log PCT = a + b1 log posted + b2 n + b3 same-game frac + b4 same-player frac', coef=[round(float(v), 4) for v in c],
    sp_frac_coef=round(float(c[4]), 4), sp_frac_ci=ci(bb[:, 4]), PCT_mult_all_pairs=round(math.exp(c[4]), 4), PCT_mult_ci=[round(math.exp(v), 4) for v in ci(bb[:, 4])],
    sg_frac_coef=round(float(c[3]), 4), sg_frac_ci=ci(bb[:, 3]))
RES['m_struct_cells'] = M['n']
json.dump(RES, open(os.path.join(H, 'exp153_idea185_results.json'), 'w'), indent=1)
for k, v in RES.items():
    print('==', k)
    if isinstance(v, dict):
        for w, r in v.items(): print('  ', w, json.dumps(r))
    else: print('  ', v)
