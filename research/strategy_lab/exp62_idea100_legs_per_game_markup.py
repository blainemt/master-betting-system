#!/usr/bin/env python3
"""Exp 62 = IDEA-100 (DESCRIPTIVE ONLY): within n_legs buckets, is the residual combo markup different for sparse (<= 3 legs per game)
vs dense (>= 8 legs per game) tickets? PAPER / READ-ONLY, no network, no outcomes used (prices only).
Data: exactly the Exp 57 rows (same loader, executed verbatim from exp57_idea95_combo_corr_pricing.py up to the DataFrame line; nothing refit).
Residual r = log(p / prod leg asks) - log U, U = Gaussian-copula uplift at rho = 0.0325 FROZEN (Exp 47 TRAIN).
Declared before computing:
 - legs per game (LPG) = n_legs / n_games (mean legs per game key = ticker segment 2). Sensitivity: max legs in any one game.
 - Groups: SPARSE LPG <= 3, DENSE LPG >= 8; middle (3, 8) reported as a count only.
 - n_legs buckets: 2-9, 10-19, 20-39, 40+.
 - Fills and quotes are NEVER pooled: separate rows, each with n, n_days (distinct PT dates), n_games (distinct game keys).
 - Per cell: median and mean r, and markup exp(median r). Per bucket with both groups >= 3 rows: DENSE - SPARSE difference of medians.
 - No CI-based verdict, no p-values: descriptive only. A forward prereg (PREREG_IDEA100_LPG_MARKUP.md) is the only route to a claim.
COUNTERARGUMENT: fills are n = 32 over 6 nights and quotes come from 2 nights in one period; LPG is collinear with n_legs and with
the builder's construction style on a given night, so a cell gap can be a night effect. Expect INCONCLUSIVE.
"""
import os, collections, json
H = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(H, 'exp57_idea95_combo_corr_pricing.py')).read()
src = src[:src.index('D = pd.DataFrame(rows)')]
head, loop = src.split("rows, cov = [], collections.Counter()")
g = {'__file__': os.path.join(H, 'exp57_idea95_combo_corr_pricing.py'), '__name__': 'exp57_loader'}; exec(compile(head, 'exp57_loader', 'exec'), g)
pd, np = g['pd'], g['np']
# row() is wrapped (not changed) to also record game keys and max legs per game; the loader loop then runs once, verbatim.
rows2 = []
def row2(legs, p, night, srcn, ident):
    r = g['_row_orig'](legs, p, night, srcn, ident)
    c = collections.Counter(t.split('-')[1] for t, _ in legs if t.count('-') >= 1)
    r['max_pg'] = max(c.values()) if c else 1; r['games'] = sorted(c); return r
g['_row_orig'] = g['row']; g['row'] = row2
exec(compile("rows, cov = [], collections.Counter()" + loop, 'exp57_loop', 'exec'), g)
D = pd.DataFrame(g['rows']); assert len(D) == len(g['rows'])
D['r'] = D.y - D.logU; D['lpg'] = D.n_legs / D.n_games
D['bucket'] = pd.cut(D.n_legs, [1, 9, 19, 39, 10**6], labels=['2-9', '10-19', '20-39', '40+'])
def cells(col, sparse, dense):
    out = []
    for s in ('fill', 'quote'):
        for b in ['2-9', '10-19', '20-39', '40+']:
            x = D[(D.src == s) & (D.bucket == b)]; grp = {'SPARSE': x[sparse(x[col])], 'DENSE': x[dense(x[col])]}
            rec = dict(src=s, n_legs_bucket=b, n_total=len(x), n_middle=len(x) - len(grp['SPARSE']) - len(grp['DENSE']))
            for k, y in grp.items():
                rec[k] = dict(n=len(y), n_days=int(y.night.nunique()), n_games=len({gg for L in y.games for gg in L}),
                              date_min=y.night.min() if len(y) else None, date_max=y.night.max() if len(y) else None,
                              median_r=round(float(y.r.median()), 3) if len(y) else None, mean_r=round(float(y.r.mean()), 3) if len(y) else None,
                              markup_x=round(float(np.exp(y.r.median())), 3) if len(y) else None)
            rec['dense_minus_sparse_median'] = round(rec['DENSE']['median_r'] - rec['SPARSE']['median_r'], 3) if min(rec['SPARSE']['n'], rec['DENSE']['n']) >= 3 else None
            out.append(rec)
    return out
OUT = dict(n_rows=len(D), by_src={s: dict(n=int((D.src == s).sum()), n_days=int(D[D.src == s].night.nunique()), date_min=D[D.src == s].night.min(), date_max=D[D.src == s].night.max()) for s in ('fill', 'quote')},
           primary_mean_lpg=cells('lpg', lambda v: v <= 3, lambda v: v >= 8), sensitivity_max_per_game=cells('max_pg', lambda v: v <= 3, lambda v: v >= 8),
           corr_lpg_nlegs={s: round(float(np.corrcoef(D[D.src == s].lpg, D[D.src == s].n_legs)[0, 1]), 3) for s in ('fill', 'quote')})
json.dump(OUT, open(os.path.join(H, 'exp62_idea100_results.json'), 'w'), indent=1, default=str)
print(json.dumps(OUT['by_src']), OUT['corr_lpg_nlegs'])
for lab in ('primary_mean_lpg', 'sensitivity_max_per_game'):
    print('==', lab)
    for c in OUT[lab]:
        S, Dn = c['SPARSE'], c['DENSE']
        print(c['src'], c['n_legs_bucket'], 'tot', c['n_total'], 'mid', c['n_middle'], '| SPARSE n', S['n'], 'd', S['n_days'], 'g', S['n_games'], 'med', S['median_r'], '| DENSE n', Dn['n'], 'd', Dn['n_days'], 'g', Dn['n_games'], 'med', Dn['median_r'], '| diff', c['dense_minus_sparse_median'])
