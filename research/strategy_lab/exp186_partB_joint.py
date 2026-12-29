"""Exp 186 Part B: IDEA-242 which joint does the maker price. Spec exp186_SPEC_exploratory.md (hashed first). Read-only."""
import os, sys, json, math, collections, time, multiprocessing as mp
import numpy as np
from datetime import datetime
from zoneinfo import ZoneInfo
sys.path.insert(0, '/workspace/master-betting/research/strategy_lab')
import exp186_lib as L
TR = L.TR; SD = L.SD; R = L.R; PT = ZoneInfo('America/Los_Angeles'); B = 4000; rng = np.random.default_rng(242); T0 = time.time()
src = open(f'{SD}/exp182_partA_ceiling.py').read(); ns = {'__name__': 'e182A'}; exec(compile(src[:src.index('def lab(P)')], 'e182A_prefix', 'exec'), ns)
D, byid, Trec = ns['D'], ns['byid'], ns['Trec']; ask_of = L.NS['ns']['v2'].ask_of
out = dict(spec_sha256=open(f'{SD}/exp186_SHA256_spec.txt').read().split()[0], seed=242, B=B)
def legs_for(d):
    if d['src'] == 'dec': return Trec[d['key']].get('legs')
    r = byid.get(d['key'])
    if not r: return None
    if r.get('legs'): return r['legs']
    lf = r.get('legs_file')
    if lf and os.path.exists(f'{R}/{lf}'):
        z = json.load(open(f'{R}/{lf}')); return z if isinstance(z, list) else (z.get('legs') if isinstance(z, dict) else None)
rows = []; excl = collections.Counter()
for d in D:
    if d.get('ingame'): excl['ingame'] += 1; continue
    Lg = legs_for(d)
    if not Lg: excl[f"{d['src']}:nolegs"] += 1; continue
    legs = []; approx = 0
    for l in Lg:
        if not isinstance(l, dict): legs = None; break
        t = l.get('ticker') or l.get('kalshi_ticker') or l.get('market_ticker'); side = (l.get('side') or 'yes').lower()
        if d['src'] == 'dec': p = ask_of(l)
        else:
            ya = l.get('yes_ask') if l.get('yes_ask') is not None else l.get('yes_ask_cents'); 
            if ya is None: legs = None; break
            ya = float(ya) / (100.0 if float(ya) > 1.5 else 1.0); p = ya; approx += (side == 'no')   # Addendum 2: stored F uses yes_ask as the leg price for NO legs too (pre-Dec NO-ask bug)
        if t is None or p is None or not (0 < p < 1): legs = None; break
        legs.append((t, side, float(p)))
    if not legs: excl[f"{d['src']}:no_leg_ask"] += 1; continue
    if abs(-sum(math.log(p) for _, _, p in legs) - math.log(d['F'])) > 0.02: excl[f"{d['src']}:legs_inconsistent_with_stored_F"] += 1; continue
    rows.append(dict(kind='fill', night=d['night'], key=d['key'], F=d['F'], mult=d['fill'], legs=legs, n_no_approx=approx, src=d['src']))
Q = json.load(open(f'{R}/research/ideas/run56_precheck/quotes_norm.json'))
for q in Q:
    Lg = q.get('legs') or []
    if not q.get('best_mult') or not Lg or not all(isinstance(l, (list, tuple)) and len(l) > 2 and l[2] is not None and l[0] for l in Lg): excl['quote:unusable'] += 1; continue
    night = datetime.fromisoformat(q['ts']).astimezone(PT).date().isoformat()
    rows.append(dict(kind='quote', night=night, key=q['rfq'], F=q['posted'], mult=q['best_mult'], legs=[(l[0], (l[1] or 'yes').lower(), float(l[2])) for l in Lg], n_no_approx=0, src=q['src']))
out['n_rows'] = len(rows); out['excluded'] = dict(excl)
def work(r):
    legs = r['legs']; by = collections.defaultdict(list)
    for t, s, p in legs: by[TR.parse_leg(t, s)['game'] or t].append((t, s, p))
    lp = {'ind': 0.0, 'flat': 0.0, 'typed': 0.0}; mx = 0
    for g, items in by.items():
        mx = max(mx, len(items)); ps = [p for _, _, p in items]; lp['ind'] += sum(math.log(p) for p in ps)
        if len(items) == 1:
            lp['flat'] += math.log(ps[0]); lp['typed'] += math.log(ps[0]); continue
        lg = [TR.parse_leg(t, s) for t, s, _ in items]; sd = [s for _, s, _ in items]
        Rf, _ = L.corr_signed(lg, sd, flat=True); Rt, _ = L.corr_signed(lg, sd, signed=True)
        sd_ = 186 + TR.hash_game(g) % 100000
        lp['flat'] += math.log(max(L.pall(ps, Rf, sd_), 1e-300)); lp['typed'] += math.log(max(L.pall(ps, Rt, sd_), 1e-300))
    r = dict(r); r['lnadj_flat'] = lp['ind'] - lp['flat']; r['lnadj_typed'] = lp['ind'] - lp['typed']; r['share'] = mx / len(legs); r['n'] = len(legs); r['ln_F_from_legs'] = -lp['ind']; return r
with mp.get_context('fork').Pool(4) as pl: rows = pl.map(work, rows, chunksize=2)
print('typed/flat done', round(time.time() - T0), 's', flush=True)
chk = [abs(r['ln_F_from_legs'] - math.log(r['F'])) for r in rows if r['kind'] == 'quote' or r['src'] == 'dec']
out['F_vs_prod_ask_check'] = dict(n=len(chk), median_abs_dlnF=float(np.median(chk)), max_abs_dlnF=float(np.max(chk)), note='stored F vs prod 1/leg ask; ~0 for quotes and Dec fills; old fills use stored F (approx NO asks)')
for r in rows:
    r['lnF_ind'] = math.log(r['F']); r['lnF_flat'] = r['lnF_ind'] + r['lnadj_flat']; r['lnF_typed'] = r['lnF_ind'] + r['lnadj_typed']; r['y'] = math.log(r['mult'])
out['correction_summary'] = dict(
    flat_lnadj_median=float(np.median([r['lnadj_flat'] for r in rows])), typed_lnadj_median=float(np.median([r['lnadj_typed'] for r in rows])),
    flat_lnadj_p90=float(np.percentile([r['lnadj_flat'] for r in rows], 90)), typed_lnadj_p90=float(np.percentile([r['lnadj_typed'] for r in rows], 90)),
    typed_minus_flat_lnadj_median=float(np.median([r['lnadj_typed'] - r['lnadj_flat'] for r in rows])), corr_typed_flat_lnF=float(np.corrcoef([r['lnF_typed'] for r in rows], [r['lnF_flat'] for r in rows])[0, 1]), corr_ind_flat_lnF=float(np.corrcoef([r['lnF_ind'] for r in rows], [r['lnF_flat'] for r in rows])[0, 1]))
def design(S, J, share=True, qd=True):
    cols = [np.ones(len(S)), np.array([r[f'lnF_{J}'] for r in S])]
    if share: cols.append(np.array([r['share'] for r in S]))
    if qd: cols.append(np.array([1.0 if r['kind'] == 'quote' else 0.0 for r in S]))
    X = np.vstack(cols).T
    # drop all-constant dummy columns
    keep = [0] + [j for j in range(1, X.shape[1]) if np.std(X[:, j]) > 0]; return X[:, keep], keep
def lono(S, J, share, qd):
    nights = sorted({r['night'] for r in S}); y = np.array([r['y'] for r in S]); nt = np.array([r['night'] for r in S]); err = np.full(len(S), np.nan)
    X, _ = design(S, J, share, qd)
    for n in nights:
        te = nt == n
        if te.all() or (~te).sum() < X.shape[1] + 1: continue
        b = np.linalg.lstsq(X[~te], y[~te], rcond=None)[0]; err[te] = y[te] - X[te] @ b
    return err, nt
def boot_improve(errA, errB, nt, B=B):
    ok = ~np.isnan(errA) & ~np.isnan(errB); nights = sorted(set(nt[ok])); sa = {n: (float((errA[ok & (nt == n)] ** 2).sum()), float((errB[ok & (nt == n)] ** 2).sum()), int((ok & (nt == n)).sum())) for n in nights}
    def stat(ns_):
        a = sum(sa[n][0] for n in ns_); b = sum(sa[n][1] for n in ns_); c = sum(sa[n][2] for n in ns_); return 1 - math.sqrt(a / c) / math.sqrt(b / c)
    pt = stat(nights); bs = [stat([nights[i] for i in rng.integers(len(nights), size=len(nights))]) for _ in range(B)]
    return pt, [float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))]
def view(S, name):
    res = dict(n_rows=len(S), nights=len({r['night'] for r in S}), date_min=min(r['night'] for r in S), date_max=max(r['night'] for r in S), n_days=len({r['night'] for r in S}), n_quotes=sum(r['kind'] == 'quote' for r in S), n_fills=sum(r['kind'] == 'fill' for r in S),
               n_games=None, TOO_SHORT=len({r['night'] for r in S}) < 14, rmse={}, improve={}, coef={})
    qd = res['n_quotes'] > 0 and res['n_fills'] > 0; errs = {}; nt = None
    for share in (True, False):
        for J in ('ind', 'flat', 'typed'):
            e, nt = lono(S, J, share, qd); errs[(J, share)] = e; res['rmse'][f'{J}|{"share" if share else "noshare"}'] = float(np.sqrt(np.nanmean(e ** 2)))
    for share in (True, False):
        for A, Bm in (('flat', 'ind'), ('typed', 'ind'), ('typed', 'flat')):
            pt, ci = boot_improve(errs[(A, share)], errs[(Bm, share)], nt); res['improve'][f'{A}_vs_{Bm}|{"share" if share else "noshare"}'] = dict(pct=round(100 * pt, 3), CI95=[round(100 * ci[0], 3), round(100 * ci[1], 3)], excludes_0=bool(ci[0] > 0 or ci[1] < 0))
    for share_nm, (e1, e0) in {'share_helps_ind': (errs[('ind', True)], errs[('ind', False)]), 'share_helps_typed': (errs[('typed', True)], errs[('typed', False)])}.items():
        pt, ci = boot_improve(e1, e0, nt); res['improve'][share_nm] = dict(pct=round(100 * pt, 3), CI95=[round(100 * ci[0], 3), round(100 * ci[1], 3)], excludes_0=bool(ci[0] > 0 or ci[1] < 0))
    for J in ('ind', 'flat', 'typed'):
        X, keep = design(S, J, True, qd); b = np.linalg.lstsq(X, np.array([r['y'] for r in S]), rcond=None)[0]; names = ['a', 'b_lnF', 'c_share', 'd_quote'];
        res['coef'][J] = {names[k]: round(float(v), 4) for k, v in zip(keep, b)}
    # pass: one joint >= 10% better CV RMSE than BOTH others (share model) with the CI excluding 0 on the favourable side
    imp = res['improve']; fi, ti, tf = imp['flat_vs_ind|share'], imp['typed_vs_ind|share'], imp['typed_vs_flat|share']
    better = lambda x: x['pct'] >= 10 and x['CI95'][0] > 0; worse = lambda x: x['pct'] <= -10 and x['CI95'][1] < 0
    cand = []
    if better(ti) and better(tf): cand.append('typed')
    if better(fi) and worse(tf): cand.append('flat')
    if worse(fi) and worse(ti): cand.append('ind')
    res['PASS_joint'] = cand
    return res
out['view_ALL'] = view(rows, 'ALL'); decrows = [r for r in rows if '2026-12-01' <= r['night'] <= '2026-12-03']; out['view_DEC_ONLY'] = view(decrows, 'DEC')
out['view_ALL_fills_only'] = view([r for r in rows if r['kind'] == 'fill'], 'fills_only'); out['view_ALL_quotes_only'] = view([r for r in rows if r['kind'] == 'quote'], 'quotes_only')
out['rows'] = [dict(kind=r['kind'], night=r['night'], key=r['key'], src=r['src'], n=r['n'], share=round(r['share'], 4), lnF_ind=round(r['lnF_ind'], 4), lnadj_flat=round(r['lnadj_flat'], 4), lnadj_typed=round(r['lnadj_typed'], 4), y=round(r['y'], 4), mult=r['mult'], F=r['F']) for r in rows]
out['caveats'] = ['Pre-Dec fill leg asks: NO legs use 1 - yes_ask (approx); F is the stored fair-at-ask.', 'Quotes are gross best_mult; fills all-in; a quote dummy absorbs the level.', 'ind/flat/typed fair differ only through same-game pairs, so lnF_J are almost collinear; CV differences are expected to be tiny.', 'Most quote rows are Nov 29 NFL (typed == flat for non-NBA pairs).']
json.dump(out, open(f'{SD}/exp186_partB_joint_results.json', 'w'), indent=1, default=str); print('done', round(time.time() - T0), 's', flush=True)
