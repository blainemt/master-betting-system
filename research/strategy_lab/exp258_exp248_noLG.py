#!/usr/bin/env python3
"""Exp 258b = Exp 248 rerun WITHOUT leg_grades (reuse counts and exclusion from exp258_noLG_loader clean tickets; outcomes/asks from the Exp 237 legs_table as before). Variants V1/V2. Original docstring: Exp 248: Scout #251 leg-reuse back-OOS on legs never on a scout-graded ticket. Spec exp248_SPEC_scout251_reuse.md (hash exp248_SHA256.txt). Read-only."""
import json, collections, os, sys
import numpy as np
H = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(H))
def ev(t): p = str(t).split('-'); return p[1] if len(p) > 1 else str(t)
def e_leg(y, a): return y - a - 0.07 * a * (1 - a)
import sys; sys.path.insert(0, H); sys.dont_write_bytecode = True
import exp258_noLG_loader as NL
VARIANT = sys.argv[1] if len(sys.argv) > 1 else 'V2'   # V1: no independence exclusion; V2: exclude legs on receipt/placed-file tickets (analog of "scout-graded")
CL = NL.clean_latest()
sc = {t: {(l['market_ticker'], l['side']) for l in r['legs']} for t, r in CL.items()}
graded = {t for t, r in CL.items() if r['src'] == 'receipt_or_placed_file'} if VARIANT == 'V2' else set()
cnt = collections.Counter(k for v in sc.values() for k in v)
gl = set(k for t in graded for k in sc[t])
lt = json.load(open(os.path.join(H, 'exp237_backfill/legs_table.json')))
S = [dict(x, reuse=cnt[(x['ticker'], x['side'])], game=ev(x['ticker'])) for x in lt if (x['ticker'], x['side']) not in gl]
rng = np.random.default_rng(248); B = 4000
def stats(s):
    y = np.array([x['y'] for x in s]); a = np.array([x['ask'] for x in s])
    return y - a, e_leg(y, a)
def boot(groups_a, groups_b=None, key='game'):
    """cluster bootstrap of mean(hit-ask) for a, or a-b contrast (clusters resampled jointly)"""
    allg = sorted({x[key] for x in groups_a} | ({x[key] for x in groups_b} if groups_b else set()))
    ia = collections.defaultdict(list); ib = collections.defaultdict(list)
    for x in groups_a: ia[x[key]].append(x['y'] - x['ask'])
    if groups_b:
        for x in groups_b: ib[x[key]].append(x['y'] - x['ask'])
    idx = np.arange(len(allg)); out = []
    sa = np.array([sum(ia[g]) for g in allg]); na = np.array([len(ia[g]) for g in allg])
    sb = np.array([sum(ib[g]) for g in allg]); nb = np.array([len(ib[g]) for g in allg])
    for _ in range(B):
        k = rng.choice(idx, len(idx))
        ma = sa[k].sum() / max(na[k].sum(), 1)
        if groups_b: out.append(ma - sb[k].sum() / max(nb[k].sum(), 1))
        else: out.append(ma)
    return [round(100 * float(np.percentile(out, 2.5)), 2), round(100 * float(np.percentile(out, 97.5)), 2)]
def cell(s, label):
    if not s: return dict(label=label, n=0)
    d, e = stats(s)
    return dict(label=label, n=len(s), games=len({x['game'] for x in s}), dates=len({x['legdate'] for x in s}),
                date_min=min(x['legdate'] for x in s), date_max=max(x['legdate'] for x in s),
                hit=round(100 * float(np.mean([x['y'] for x in s])), 2), ask=round(100 * float(np.mean([x['ask'] for x in s])), 2),
                hit_minus_ask_pp=round(100 * float(d.mean()), 2), ci95_game=boot(s), ci95_date=boot(s, key='legdate'), e_ask_c=round(100 * float(e.mean()), 2))
def contrast(a, b, label):
    if not a or not b: return dict(label=label, n_a=len(a), n_b=len(b))
    da, _ = stats(a); db, _ = stats(b)
    return dict(label=label, n_a=len(a), n_b=len(b), contrast_pp=round(100 * float(da.mean() - db.mean()), 2), ci95_game=boot(a, b), ci95_date=boot(a, b, key='legdate'))
lt80 = [x for x in S if x['ask'] < 0.80]
res = dict(exp=248, spec='exp248_SPEC_scout251_reuse.md', n_slice=len(S), n_tickets_with_legs=len(sc), n_scout_graded_tickets=len(graded))
res['A'] = cell([x for x in lt80 if x['reuse'] >= 3], 'A ask<.80 reuse>=3')
res['A_ref_reuse1'] = cell([x for x in lt80 if x['reuse'] == 1], 'ref ask<.80 reuse=1')
res['B'] = contrast([x for x in lt80 if x['reuse'] >= 3], [x for x in lt80 if x['reuse'] == 1], 'B contrast reuse>=3 - reuse=1, ask<.80')
res['C'] = cell([x for x in lt80 if x['reuse'] >= 4], 'C ask<.80 reuse>=4 (scout cell)')
res['desc'] = {f'{c} reuse={r}': cell([x for x in S if (x['ask'] < .8) == (c == 'lt80') and min(x['reuse'], 4) == r], f'{c} reuse={r}{"+" if r == 4 else ""}') for c in ('lt80', 'ge80') for r in (1, 2, 3, 4)}
curve = []
for k in (2, 3, 4):
    for cut in (0.75, 0.80, 0.85):
        for sp in ('all', 'exNFLCFB'):
            base = [x for x in S if x['ask'] < cut and (sp == 'all' or x['sport'] not in ('nfl', 'cfb'))]
            curve.append(dict(k=k, cut=cut, sports=sp, **contrast([x for x in base if x['reuse'] >= k], [x for x in base if x['reuse'] == 1], f'k>={k} cut<{cut} {sp}')))
res['spec_curve'] = curve
valid = [c for c in curve if 'contrast_pp' in c]
res['spec_curve_summary'] = dict(n=len(valid), neg=sum(c['contrast_pp'] < 0 for c in valid), neg_ci_clear=sum(c['ci95_game'][1] < 0 for c in valid),
                                 rng=[min(c['contrast_pp'] for c in valid), max(c['contrast_pp'] for c in valid)])
A, Bc = res['A'], res['B']
if A['hit_minus_ask_pp'] >= 0: v = 'KILLED'
elif Bc['contrast_pp'] < 0 and Bc['ci95_game'][1] < 0: v = 'SUPPORTED'
else: v = 'INCONCLUSIVE'
if A['n'] < 150 or A['dates'] < 14: v += ' (UNDERPOWERED)'
res['verdict'] = v; res['m_cells'] = 21
json.dump(res, open(os.path.join(H, 'exp258_exp248_noLG_%s_results.json' % VARIANT), 'w'), indent=1)
L = [f"# Exp 258b (Exp 248 no-LG {VARIANT}) results: Scout #251 leg reuse, independent backfill legs (n {len(S)})", f"VERDICT: {v}", '']
for kk in ('A', 'A_ref_reuse1', 'B', 'C'): L.append(f"- {kk}: {json.dumps(res[kk])}")
L.append('- descriptive:'); L += [f"  - {json.dumps(c)}" for c in res['desc'].values()]
L.append(f"- spec curve: {json.dumps(res['spec_curve_summary'])}"); L += [f"  - {c['label']}: {c.get('contrast_pp')} {c.get('ci95_game')} n_a {c['n_a']}" for c in curve]
open(os.path.join(H, 'exp258_exp248_noLG_%s_results.md' % VARIANT), 'w').write('\n'.join(L) + '\n'); print('\n'.join(L))
