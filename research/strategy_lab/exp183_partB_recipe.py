"""Exp 183 Part B: IDEA-236 1000x recipe regression. Spec exp183_SPEC_exploratory.md (hashed first). Read-only."""
import os, json, math, re, collections, datetime
import numpy as np
R = '/workspace/master-betting'; SD = f'{R}/research/strategy_lab'
src = open(f'{SD}/exp182_partA_ceiling.py').read(); ns = {'__name__': 'e182A'}; exec(compile(src[:src.index('def lab(P)')], 'e182A_prefix', 'exec'), ns)
D, byid, Trec, pt, TM = ns['D'], ns['byid'], ns['Trec'], ns['pt'], ns['TM']
B = 4000; rng = np.random.default_rng(183); KNEE = math.log(1721.0)
out = dict(spec_sha256=open(f'{SD}/exp183_SHA256_spec.txt').read().split()[0], seed=183, B=B, knee_frozen=1721)
def famof(t):
    t = str(t or '')
    if t.startswith(('KXNBAPTS', 'KXNBAREB', 'KXNBAAST', 'KXNBA3PT')): return 'props'
    if t.startswith('KXNBA'): return 'nbaother'
    if t.startswith('KXNHL'): return 'nhl'
    if t.startswith('KXNFL'): return 'nfl'
    return 'cbb_other'
def iso(s):
    try: return datetime.datetime.fromisoformat(str(s).replace('Z', '+00:00'))
    except Exception: return None
def leginfo(L):
    """L: list of leg dicts or tickers -> dict(n, fams, games, start)"""
    fams = []; games = set(); starts = []
    for l in L:
        if isinstance(l, (list, tuple)): t = l[0]; l = {'ticker': t}
        t = l.get('kalshi_ticker') or l.get('ticker') or l.get('market_ticker')
        if t: fams.append(famof(t)); p = str(t).split('-'); games.add(p[1] if len(p) > 1 else str(t))
        else:
            mk = str(l.get('market') or ''); st = str(l.get('stat') or '')
            fams.append('props' if mk.startswith('PROP:') or st in ('pts', 'reb', 'ast', 'tpm') else famof(st) if st.startswith('KX') else 'cbb_other')
            if l.get('game'): games.add(str(l['game']))
        for k in ('start_utc', 'tip'):
            z = iso(l.get(k)) if l.get(k) else None
            if z and z.tzinfo: starts.append(z); break
    if not fams: return None
    c = collections.Counter(fams); n = len(fams)
    return dict(n=n, s_props=c['props'] / n, s_nhl=c['nhl'] / n, s_nfl=c['nfl'] / n, s_cbb=c['cbb_other'] / n, games=max(len(games), 1) if games else None, start=min(starts) if starts else None)
def legs_for(d):
    if d['src'] == 'dec': return Trec[d['key']].get('legs')
    r = byid.get(d['key'])
    if not r: return None
    if r.get('legs'): return r['legs']
    lf = r.get('legs_file')
    if lf and os.path.exists(f'{R}/{lf}'):
        z = json.load(open(f'{R}/{lf}')); return z if isinstance(z, list) else (z.get('legs') if isinstance(z, dict) else None)
    return None
def placed(d):
    r = Trec.get(d['key']) if d['src'] == 'dec' else byid.get(d['key']); return pt((r or {}).get('ts_pt') or (r or {}).get('placed_at')) if r else None
rows = []
for d in D:
    if d['ingame']: continue
    L = legs_for(d); li = leginfo(L) if L else None; ts = placed(d)
    ttk = None
    if li and li['start'] and ts: ttk = max((li['start'] - ts).total_seconds() / 3600, 0.0)
    elif d.get('ttk') is not None: ttk = max(float(d['ttk']), 0.0)
    nlegs = li['n'] if li else d['n']
    rows.append(dict(night=d['night'], src=d['src'], key=d['key'], lnF=math.log(d['F']), F=d['F'], mult=d['fill'], y=math.log(d['fill']), nlegs=nlegs, lnleg=math.log(nlegs) if nlegs else None,
                     s_props=li['s_props'] if li else None, s_nhl=li['s_nhl'] if li else None, s_nfl=li['s_nfl'] if li else None, s_cbb=li['s_cbb'] if li else None,
                     lngames=math.log(li['games']) if li and li['games'] else None, tip=math.log1p(ttk) if ttk is not None else None, hour=(d.get('hour')), dec=float(d['night'] >= '2026-12-01')))
QR = []
Q = json.load(open(f'{R}/research/ideas/run56_precheck/quotes_norm.json'))
for q in Q:
    if not (q.get('posted') and q['posted'] >= 1.5 and q.get('best_mult')): continue
    ts = pt(q['ts']); li = leginfo(q['legs']) if q.get('legs') else None
    nlegs = li['n'] if li else q.get('n_legs')
    QR.append(dict(night=ts.strftime('%Y-%m-%d'), src='quote', key=q['rfq'], lnF=math.log(q['posted']), F=q['posted'], mult=q['best_mult'], y=math.log(q['best_mult']), nlegs=nlegs, lnleg=math.log(nlegs) if nlegs else None,
                   s_props=li['s_props'] if li else None, s_nhl=li['s_nhl'] if li else None, s_nfl=li['s_nfl'] if li else None, s_cbb=li['s_cbb'] if li else None, lngames=math.log(li['games']) if li and li['games'] else None, tip=None, hour=ts.hour + ts.minute / 60, dec=float(ts.strftime('%Y-%m-%d') >= '2026-12-01')))
FEATS = ['lnleg', 's_props', 's_nhl', 's_nfl', 's_cbb', 'lngames', 'tip', 'hour', 'dec']
def cover(R_): return {f: int(sum(r[f] is not None for r in R_)) for f in FEATS}
def design(R_, feats):
    x1 = np.array([min(r['lnF'], KNEE) for r in R_]); x2 = np.array([max(r['lnF'] - KNEE, 0.) for r in R_])
    cols = [np.ones(len(R_)), x1, x2]
    for f in feats:
        v = np.array([float(r[f]) for r in R_]); sd = v.std(); cols.append((v - v.mean()) / sd if sd > 0 else np.zeros(len(R_)))
    return np.vstack(cols).T
def fit(X, y): return np.linalg.lstsq(X, y, rcond=None)[0]
def lono(R_, feats):
    X = design(R_, feats); y = np.array([r['y'] for r in R_]); nights = np.array([r['night'] for r in R_]); err = np.zeros(len(R_))
    for n in set(nights):
        te = nights == n; b = fit(X[~te], y[~te]); err[te] = y[te] - X[te] @ b
    return float(np.sqrt((err ** 2).mean()))
def boot_coef(R_, feats, which, nb=B):
    byn = collections.defaultdict(list)
    for r in R_: byn[r['night']].append(r)
    ks = sorted(byn); X0 = design(R_, feats); idx_of = {f: 3 + i for i, f in enumerate(feats)}; vals = []
    for _ in range(nb):
        pick = rng.integers(len(ks), size=len(ks)); Q_ = [r for i in pick for r in byn[ks[i]]]
        if len({r['night'] for r in Q_}) < 2: continue
        X = design(Q_, feats); y = np.array([r['y'] for r in Q_]); b = fit(X, y); vals.append([b[idx_of[f]] for f in which])
    vals = np.array(vals); return vals
def analyse(R_, label, feats_avail):
    res = dict(label=label, n=len(R_), nights=len({r['night'] for r in R_}), date_min=min(r['night'] for r in R_), date_max=max(r['night'] for r in R_), coverage=cover(R_))
    single = {}
    for f in feats_avail:
        S = [r for r in R_ if r[f] is not None]
        if len(S) < 20 or len({r['night'] for r in S}) < 3 or np.std([float(r[f]) for r in S]) == 0: single[f] = dict(n=len(S), note='insufficient / constant'); continue
        e0 = lono(S, []); e1 = lono(S, [f]); X = design(S, [f]); y = np.array([r['y'] for r in S]); b = fit(X, y); bs = boot_coef(S, [f], [f], nb=B)[:, 0]
        lo, hi = np.percentile(bs, [2.5, 97.5]); single[f] = dict(n=len(S), nights=len({r['night'] for r in S}), coef_std=round(float(b[3]), 4), CI95=[round(float(lo), 4), round(float(hi), 4)], cv_rmse_M0=round(e0, 4), cv_rmse_M0_f=round(e1, 4), cv_improvement_pct=round((1 - e1 / e0) * 100, 2), ci_excludes_0=bool(lo > 0 or hi < 0),
                                                                    PASS=bool((lo > 0 or hi < 0) and (1 - e1 / e0) >= .10))
    res['single_feature'] = single; res['n_features_tried'] = len(single); res['any_pass'] = [f for f, v in single.items() if v.get('PASS')]
    # builder block (no tip) and Dec test
    bf = [f for f in ('lnleg', 's_props', 's_nhl', 's_nfl', 's_cbb', 'lngames', 'hour') if f in feats_avail]
    S = [r for r in R_ if all(r[f] is not None for f in bf)]
    S = [r for r in S]; const = [f for f in bf if np.std([float(r[f]) for r in S]) == 0] if S else bf; bf = [f for f in bf if f not in const]
    if len(S) >= 30 and len({r['night'] for r in S}) >= 3:
        e0 = lono(S, []); eD = lono(S, ['dec']); eB = lono(S, bf); eBD = lono(S, bf + ['dec'])
        y = np.array([r['y'] for r in S]); b1 = fit(design(S, ['dec']), y)[3]; b3 = fit(design(S, bf + ['dec']), y)[3 + len(bf)]
        byn = collections.defaultdict(list)
        for r in S: byn[r['night']].append(r)
        ks = sorted(byn); sh = []; bd1 = []; bd3 = []
        for _ in range(B):
            pick = rng.integers(len(ks), size=len(ks)); Q_ = [r for i in pick for r in byn[ks[i]]]
            if len({r['dec'] for r in Q_}) < 2: continue
            yy = np.array([r['y'] for r in Q_]); c1 = fit(design(Q_, ['dec']), yy)[3]; c3 = fit(design(Q_, bf + ['dec']), yy)[3 + len(bf)]; bd1.append(c1); bd3.append(c3)
            if abs(c1) > 1e-6: sh.append(1 - abs(c3) / abs(c1))
        res['builder_block'] = dict(n=len(S), nights=len({r['night'] for r in S}), features=bf, dropped_constant=const, cv_rmse=dict(M0=round(e0, 4), M0_dec=round(eD, 4), M_builder=round(eB, 4), M_builder_dec=round(eBD, 4)), cv_improvement_builder_vs_M0_pct=round((1 - eB / e0) * 100, 2), cv_improvement_dec_vs_M0_pct=round((1 - eD / e0) * 100, 2),
                                    beta_dec_M0_dec=round(float(b1), 4), beta_dec_with_builder=round(float(b3), 4), beta_dec_CI_M0=[round(float(np.percentile(bd1, 2.5)), 3), round(float(np.percentile(bd1, 97.5)), 3)], beta_dec_CI_builder=[round(float(np.percentile(bd3, 2.5)), 3), round(float(np.percentile(bd3, 97.5)), 3)],
                                    dec_shrink=round(float(1 - abs(b3) / abs(b1)), 3) if abs(b1) > 1e-6 else None, dec_shrink_CI95=[round(float(np.percentile(sh, 2.5)), 3), round(float(np.percentile(sh, 97.5)), 3)] if sh else None, shrink_ge_half=bool(abs(b1) > 1e-6 and 1 - abs(b3) / abs(b1) >= .5),
                                    note='beta_dec is in standardised-dummy units (1 SD of the dummy)')
    else: res['builder_block'] = dict(n=len(S), note='too few complete-case rows')
    return res
out['FILLS'] = analyse(rows, 'FILLS pregame Oct 21-Dec 3', FEATS)
out['QUOTES'] = analyse(QR, 'QUOTES Nov 29-Dec 1 (gross best_mult vs posted)', [f for f in FEATS if f != 'tip'])
out['QUOTES']['label'] += ' ; 3 nights, Dec dummy = ONE night; TOO SHORT'
def desc(R_, thr, nm):
    hi = [r for r in R_ if r['mult'] >= thr]; lo = [r for r in R_ if r['mult'] < thr]
    def med(S, k): v = [r[k] for r in S if r[k] is not None]; return round(float(np.median(v)), 3) if v else None
    return dict(name=nm, n_hi=len(hi), n_rest=len(lo), by_night_hi=dict(collections.Counter(r['night'] for r in hi)), **{k: dict(hi=med(hi, k), rest=med(lo, k)) for k in ('F', 'nlegs', 'lngames', 's_props', 's_nhl', 's_nfl', 's_cbb', 'tip', 'hour', 'mult')})
out['descriptive_ge1000x'] = dict(fills=desc(rows, 1000, 'fills >=1000x all-in'), quotes=desc(QR, 1000, 'quotes >=1000x gross'))
out['hi_fills_list'] = [dict(night=r['night'], key=str(r['key'])[:40], mult=round(r['mult'], 1), F=round(r['F'], 1), nlegs=r['nlegs'], s_props=r['s_props'], lngames=r['lngames'], tip=r['tip']) for r in rows if r['mult'] >= 1000]
out['sample_by_src'] = dict(collections.Counter(r['src'] for r in rows))
json.dump(out, open(f'{SD}/exp183_partB_recipe_results.json', 'w'), indent=1, default=str)
def show(a):
    print(a['label'], 'n', a['n'], 'nights', a['nights'], a['date_min'], a['date_max'], 'coverage', a['coverage'])
    for f, v in a['single_feature'].items(): print('  ', f, v)
    print('  any_pass', a['any_pass'], 'features tried', a['n_features_tried']); print('  builder_block', json.dumps(a['builder_block']))
show(out['FILLS']); show(out['QUOTES']); print(json.dumps(out['descriptive_ge1000x'], indent=1)[:3500]); print(out['sample_by_src'])
