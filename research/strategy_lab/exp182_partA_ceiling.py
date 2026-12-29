"""Exp 182 Part A: IDEA-234 payout ceiling hinge, trimming, V-234a/b. Spec exp182_SPEC_exploratory.md (hashed first). Read-only; no network."""
import os, json, math, re, collections, datetime
import numpy as np
from scipy.stats import spearmanr
R = '/workspace/master-betting'; SD = f'{R}/research/strategy_lab'
# ---- reuse Exp 180 prefix + Pool (exec only the part before `def build`)
src = open(f'{SD}/exp180_partA_longticket.py').read(); ns = {'__name__': 'e180prefix'}
exec(compile(src[:src.index('def build(')], 'e180prefix', 'exec'), ns)
Pool, TM, parse, fam = ns['Pool'], ns['TM'], ns['parse'], ns['fam']; e177 = ns['ns']; Trec = e177['T']
B = 4000; rng = np.random.default_rng(234)
out = dict(spec_sha256=open(f'{SD}/exp182_SHA256_spec.txt').read().split()[0], seed=234, B=B)
rows = [json.loads(l) for l in open(f'{R}/data/real_kalshi_combos.jsonl')]
byid = {r['id']: r for r in rows if r.get('id') and r.get('event') != 'missed_legs_final_regrade'}
def pt(s):
    try: return datetime.datetime.fromisoformat(str(s).replace('Z', '+00:00')).astimezone(datetime.timezone(datetime.timedelta(hours=-8)))
    except Exception: return None
# ---------------- data assembly
D = []   # dict(F, fill, night, src, ingame, n, ttk, hour, fam, key)
e19 = json.load(open(f'{SD}/exp19_idea42_results.json'))['rows']; ids19 = set()
for r in e19:
    if not (r.get('pa') and r.get('pp')): continue
    ids19.add(r['id']); rec = byid.get(r['id'], {}); ts = pt(rec.get('placed_at') or rec.get('ts_pt')); ttk = None
    if rec.get('earliest_tip_pt') and ts: tp = pt(rec['earliest_tip_pt']); ttk = (tp - ts).total_seconds() / 3600 if tp else None
    D.append(dict(F=1 / r['pa'], fill=1 / r['pp'], night=r['date'], src='old19', ingame=bool(r['ingame']), n=r.get('size'), ttk=ttk, hour=(ts.hour + ts.minute / 60) if ts else None, fam=None, key=r['id']))
e19b = json.load(open(f'{SD}/exp19b_idea42_results.json'))['tickets']
for t in e19b:
    if t['id'] in ids19 or not t.get('ask_joint_filltime') or not t.get('pip'): continue
    ts = pt(t.get('placed_at')); D.append(dict(F=1 / t['ask_joint_filltime'], fill=1 / t['pip'], night=t['night'], src='old19b', ingame=bool(t['ingame']), n=t['n_legs'], ttk=t.get('ttk_h'), hour=(ts.hour + ts.minute / 60) if ts else None, fam=None, key=t['id']))
def tipdt(l, ticker):
    m = re.search(r'-(\d\d)([A-Z]{3})(\d\d)', ticker); tip = l.get('tip')
    if not m or not tip: return None
    mm = re.match(r'(\d+):(\d\d) (AM|PM)', str(tip))
    if not mm: return None
    mon = {'OCT': 10, 'NOV': 11, 'DEC': 12}.get(m.group(2));
    if not mon: return None
    h = int(mm.group(1)) % 12 + (12 if mm.group(3) == 'PM' else 0)
    return datetime.datetime(2000 + int(m.group(1)), mon, int(m.group(3)), h, int(mm.group(2)), tzinfo=datetime.timezone(datetime.timedelta(hours=-8)))
for x in TM:
    if not x['m'] or x['m'] <= 0: continue
    r = Trec[x['key']]; ts = pt(r.get('ts_pt')); tips = [tipdt(l, l['ticker']) for l in r['legs']]; tips = [t for t in tips if t]
    ttk = (min(tips) - ts).total_seconds() / 3600 if tips and ts else None
    fc = collections.Counter(fam(l[0]) for l in x['legs']); top, c = fc.most_common(1)[0]
    D.append(dict(F=1 / x['p_ask_t'], fill=x['m'], night=x['night'], src='dec', ingame=False, n=len(x['legs']), ttk=ttk, hour=(ts.hour + ts.minute / 60) if ts else None, fam=top if c / len(x['legs']) >= .5 else 'mixed', key=x['key']))
for tag, n, F, fill in (('A_1800', 80, 1102.68, 549.77), ('B_600', 73, 402.68, 252.64)):
    D.append(dict(F=F, fill=fill, night='2026-11-29', src='nov29x', ingame=False, n=n, ttk=None, hour=None, fam=None, key=tag))
# dedupe nov29x vs old by (night,size)
old_keys = {(d['night'], d['n']) for d in D if d['src'] in ('old19', 'old19b')}
D = [d for d in D if not (d['src'] == 'nov29x' and (d['night'], d['n']) in old_keys)]
D = [d for d in D if d['night'] >= '2026-10-21' and d['night'] <= '2026-12-03']
def lab(P):
    nights = sorted({d['night'] for d in P}); return dict(n=len(P), date_min=nights[0], date_max=nights[-1], n_days=len(nights), F_min=round(min(d['F'] for d in P), 1), F_max=round(max(d['F'] for d in P), 1), fill_min=round(min(d['fill'] for d in P), 1), fill_max=round(max(d['fill'] for d in P), 1), label=('TOO SHORT (n_days<14)' if len(nights) < 14 else 'ok n_days'))
# ---------------- hinge
GRID = [30 * 1.05 ** i for i in range(int(math.log(20000 / 30) / math.log(1.05)) + 1)]
def hinge(P, minside=6):
    x = np.log([d['F'] for d in P]); y = np.log([d['fill'] for d in P]); best = None
    for K in GRID:
        k = math.log(K)
        if (x <= k).sum() < minside or (x > k).sum() < minside: continue
        A = np.vstack([np.ones_like(x), np.minimum(x, k)]).T; co, res, *_ = np.linalg.lstsq(A, y, rcond=None); sse = float(((y - A @ co) ** 2).sum())
        if best is None or sse < best[0]: best = (sse, K, co[0], co[1])
    if best is None: return None
    A = np.vstack([np.ones_like(x), x]).T; co, *_ = np.linalg.lstsq(A, y, rcond=None); sse_l = float(((y - A @ co) ** 2).sum())
    sse, K, a, b = best; return dict(K=K, a=float(a), b=float(b), S=math.exp(a + b * math.log(K)), sse=sse, sse_line=sse_l, improv=1 - sse / sse_l)
def g(F, h):
    return math.exp(h['a'] + h['b'] * min(math.log(F), math.log(h['K'])))
def boot(P, nb=B):
    byn = collections.defaultdict(list)
    for d in P: byn[d['night']].append(d)
    ns_ = sorted(byn); Ks = []; Ss = []; bnd = 0; weak = 0
    for _ in range(nb):
        pick = rng.integers(len(ns_), size=len(ns_)); Q = [d for i in pick for d in byn[ns_[i]]]; h = hinge(Q)
        if h is None: continue
        Ks.append(h['K']); Ss.append(h['S']); bnd += (h['K'] <= GRID[0] * 1.001 or h['K'] >= GRID[-1] / 1.001); weak += (h['improv'] < .05)
    return dict(n_boot=len(Ks), K_CI95=[round(float(np.percentile(Ks, 2.5)), 0), round(float(np.percentile(Ks, 97.5)), 0)], K_median=round(float(np.median(Ks)), 0), S_CI95=[round(float(np.percentile(Ss, 2.5)), 0), round(float(np.percentile(Ss, 97.5)), 0)], share_knee_at_boundary=round(bnd / len(Ks), 3), share_improv_lt_5pct=round(weak / len(Ks), 3))
def run(name, P, do_boot=True):
    h = hinge(P)
    if h is None: return dict(name=name, **lab(P), hinge=None)
    r = dict(name=name, **lab(P), hinge=dict(K=round(h['K'], 0), a=round(h['a'], 4), b=round(h['b'], 4), plateau_S=round(h['S'], 0), SSE=round(h['sse'], 3), SSE_line=round(h['sse_line'], 3), improvement_over_line=round(h['improv'], 3)))
    if do_boot: r['boot'] = boot(P)
    return r, h
prim = [d for d in D if not d['ingame']]
res = {}
r, hP = run('PRIMARY all pregame Oct21-Dec3', prim); res['primary'] = r
rS = {}
r, hDec = run('s1 Dec1-3 only (v2 ask)', [d for d in prim if d['src'] == 'dec']); res['s1_dec_only'] = r
r2 = run('s2 pre-Dec only', [d for d in prim if d['src'] != 'dec']); res['s2_pre_dec'] = r2[0] if isinstance(r2, tuple) else r2
r3 = run('s3 drop mu<0.5', [d for d in prim if d['F'] / d['fill'] >= .5]); res['s3_drop_mu_lt_0.5'] = r3[0] if isinstance(r3, tuple) else r3
r4 = run('s4 include in-game', D); res['s4_with_ingame'] = r4[0] if isinstance(r4, tuple) else r4
# ---- extra descriptives: fills >=1000x and F>780 by era
def era(P): return dict(n=len(P), n_F_gt_780=sum(d['F'] > 780 for d in P), n_fill_ge_750=sum(d['fill'] >= 750 for d in P), n_fill_ge_1000=sum(d['fill'] >= 1000 for d in P), max_fill=round(max(d['fill'] for d in P), 1) if P else None,
                         median_fill_when_F_gt_780=round(float(np.median([d['fill'] for d in P if d['F'] > 780])), 1) if any(d['F'] > 780 for d in P) else None)
res['era_table'] = dict(dec1_3=era([d for d in prim if d['src'] == 'dec']), pre_dec=era([d for d in prim if d['src'] != 'dec']), pre_dec_by_night=[(n, era([d for d in prim if d['src'] != 'dec' and d['night'] == n])) for n in sorted({d['night'] for d in prim if d['src'] != 'dec'})])
# ---------------- quote logs
Q = json.load(open(f'{R}/research/ideas/run56_precheck/quotes_norm.json')); QD = []
for q in Q:
    ts = pt(q['ts'])
    if q.get('posted') and q['posted'] >= 1.5 and q.get('best_mult'): QD.append(dict(F=q['posted'], fill=q['best_mult'], night=ts.strftime('%Y-%m-%d'), src='quote', ingame=False, n=q.get('n_legs') or len(q['legs']), ttk=None, hour=ts.hour + ts.minute / 60, fam=None, key=q['rfq']))
res['quotes_total'] = len(Q); res['quotes_usable'] = len(QD)
if len(QD) >= 20:
    rq = run('QUOTE LOG (posted vs best_mult, gross, selection: only RFQs that got a quote)', QD); res['quotes_hinge'] = rq[0] if isinstance(rq, tuple) else rq
    if isinstance(rq, tuple): res['quotes_hinge']['quote_era_table'] = era(QD)
# ---------------- trimming
def trim_eval(name, h):
    Kk = h['K']; rows_out = []; pools = {}
    for x in TM:
        if not x['m'] or x['m'] <= 0 or 1 / x['p_ask_t'] <= Kk: continue
        night = x['night']
        if night not in pools: pools[night] = Pool(night)
        P = pools[night]; idx = {l: i for i, l in enumerate(P.L)}
        if any(l not in idx for l in x['legs']): rows_out.append(dict(key=x['key'][-8:], status='MISSING_LEG_DATA')); continue
        ix = [idx[l] for l in x['legs']]; w = P.w; F0 = math.exp(w[ix].sum()); order = sorted(ix, key=lambda i: (P.p['cal_cap'][i], P.p['ask'][i])); cur = list(ix); F = F0
        for i in order:
            if F <= Kk: break
            Fn = F / math.exp(w[i])
            if Fn >= .95 * Kk: cur.remove(i); F = Fn
        if F > Kk: rows_out.append(dict(key=x['key'][-8:], tag=x['tag'], n=len(ix), F0=round(F0, 0), status='UNTRIMMABLE', F_after=round(F, 0), n_after=len(cur))); continue
        d = dict(key=x['key'][-8:], tag=x['tag'], night=night, status='TRIMMED', n=len(ix), n_after=len(cur), F0=round(F0, 0), F1=round(F, 0), fill=x['m'], payout_ratio_model=g(F, h) / g(F0, h), g_trim=g(F, h))
        for m in ('cal_cap', 'ask'):
            li0 = float(np.log(P.p[m][ix]).sum()); li1 = float(np.log(P.p[m][cur]).sum()); lc0 = P.logP(ix, m); lc1 = P.logP(cur, m)
            d[f'P_ind_{m}'] = [math.exp(li0), math.exp(li1)]; d[f'P_cor_{m}'] = [math.exp(lc0), math.exp(lc1)]
            d[f'ratio_ind_{m}'] = math.exp(li1 - li0); d[f'ratio_cor_{m}'] = math.exp(lc1 - lc0)
            d[f'EV_ind_{m}'] = [x['m'] * math.exp(li0), x['m'] * math.exp(li1)]; d[f'EV_cor_{m}'] = [x['m'] * math.exp(lc0), x['m'] * math.exp(lc1)]
        rows_out.append(d)
    T_ = [r for r in rows_out if r.get('status') == 'TRIMMED']; s = dict(name=name, K_used=round(Kk, 0), n_over_knee=len(rows_out), n_trimmed=len(T_), n_untrimmable=sum(r.get('status') == 'UNTRIMMABLE' for r in rows_out), n_missing=sum(r.get('status') == 'MISSING_LEG_DATA' for r in rows_out))
    if T_:
        med = lambda k: round(float(np.median([r[k] for r in T_])), 3)
        s.update(median_payout_ratio_model=med('payout_ratio_model'), agg_gtrim_over_actual_fills=round(sum(r['g_trim'] for r in T_) / sum(r['fill'] for r in T_), 3),
                 median_ratio_ind_cal_cap=med('ratio_ind_cal_cap'), median_ratio_ind_ask=med('ratio_ind_ask'), median_ratio_cor_cal_cap=med('ratio_cor_cal_cap'), median_ratio_cor_ask=med('ratio_cor_ask'),
                 EV_per_dollar_sum_before_after={m: [round(float(np.sum([r[f'EV_{k}_{m}'][0] for r in T_])) / len(T_), 4), round(float(np.sum([r[f'EV_{k}_{m}'][1] for r in T_])) / len(T_), 4)] for k in ('ind', 'cor') for m in ('cal_cap', 'ask')} if False else
                 {f'{k}_{m}': [round(float(np.mean([r[f'EV_{k}_{m}'][0] for r in T_])), 4), round(float(np.mean([r[f'EV_{k}_{m}'][1] for r in T_])), 4)] for k in ('ind', 'cor') for m in ('cal_cap', 'ask')},
                 mean_legs_before_after=[round(float(np.mean([r['n'] for r in T_])), 1), round(float(np.mean([r['n_after'] for r in T_])), 1)])
    for r in rows_out:
        for k in list(r):
            if isinstance(r[k], float): r[k] = round(r[k], 5)
            if isinstance(r[k], list): r[k] = [round(v, 6) for v in r[k]]
    s['tickets'] = rows_out; return s
res['trim_primary_knee'] = trim_eval('PRIMARY knee', hP)
if hDec: res['trim_dec_knee'] = trim_eval('Dec1-3-only knee (era claim)', hDec)
# ---------------- verdict
pb = res['primary'].get('boot', {}); rng_top = res['primary']['F_max']
tp = res['trim_primary_knee']
res['verdict_inputs'] = dict(knee_point=res['primary']['hinge']['K'], knee_CI=pb.get('K_CI95'), range_top_F=rng_top, cond1_literal_CI_hi_lt_range_top=bool(pb and pb['K_CI95'][1] < rng_top), cond1_strict_CI_hi_lt_1000x=bool(pb and pb['K_CI95'][1] < 1000),
    cond2_payout=bool(tp.get('n_trimmed') and tp['median_payout_ratio_model'] >= .9 and .9 <= tp['agg_gtrim_over_actual_fills'] <= 1.1), cond3_P=bool(tp.get('n_trimmed') and tp['median_ratio_ind_cal_cap'] >= 1.5 and tp['median_ratio_ind_ask'] >= 1.5))
# ---------------- V-234a family
fa = {}
for f_ in ('NBA props', 'NHL', 'NCAAB spreads', 'other', 'mixed'):
    P = [d for d in prim if d['src'] == 'dec' and d['fam'] == f_]
    if not P: continue
    h = hinge(P, minside=3); nn = len({d['night'] for d in P}); fa[f_] = dict(n=len(P), nights=nn, F_range=[round(min(d['F'] for d in P)), round(max(d['F'] for d in P))], hinge=None if h is None else dict(K=round(h['K']), plateau=round(h['S']), b=round(h['b'], 3), improv=round(h['improv'], 3)), label='TOO THIN' if (len(P) < 15 or nn < 4) else 'ok')
res['V234a_family'] = fa
# ---------------- V-234b
def clboot(P, xk):
    Z = [d for d in P if d.get(xk) is not None]; 
    if len(Z) < 8: return dict(n=len(Z), note='too few')
    h = hP; xs = np.array([d[xk] for d in Z]); rs = np.array([math.log(d['fill']) - (h['a'] + h['b'] * min(math.log(d['F']), math.log(h['K']))) for d in Z]); rho = spearmanr(xs, rs)[0]
    byn = collections.defaultdict(list)
    for i, d in enumerate(Z): byn[d['night']].append(i)
    ns_ = sorted(byn); bs = []
    for _ in range(B):
        pick = rng.integers(len(ns_), size=len(ns_)); ii = [i for j in pick for i in byn[ns_[j]]]
        if len(ii) > 5 and len(set(xs[ii])) > 1: bs.append(spearmanr(xs[ii], rs[ii])[0])
    nn = len(ns_); return dict(n=len(Z), nights=nn, spearman=round(float(rho), 3), CI95=[round(float(np.nanpercentile(bs, 2.5)), 3), round(float(np.nanpercentile(bs, 97.5)), 3)], label='TOO THIN' if (len(Z) < 30 or nn < 8) else 'ok')
res['V234b_time'] = dict(residual_vs_hours_to_tip=clboot(prim, 'ttk'), residual_vs_PT_hour_receipts=clboot(prim, 'hour'))
QD2 = [d for d in QD]; res['V234b_quotes_hour'] = None
if len(QD2) >= 30 and 'quotes_hinge' in res and res['quotes_hinge'].get('hinge'):
    hq = hinge(QD2); xs = np.array([d['hour'] for d in QD2]); rs = np.array([math.log(d['fill']) - (hq['a'] + hq['b'] * min(math.log(d['F']), math.log(hq['K']))) for d in QD2])
    byn = collections.defaultdict(list)
    for i, d in enumerate(QD2): byn[d['night']].append(i)
    ns_ = sorted(byn); bs = []
    for _ in range(B):
        pick = rng.integers(len(ns_), size=len(ns_)); ii = [i for j in pick for i in byn[ns_[j]]]
        if len(ii) > 5 and len(set(xs[ii])) > 1: bs.append(spearmanr(xs[ii], rs[ii])[0])
    res['V234b_quotes_hour'] = dict(n=len(QD2), nights=len(ns_), spearman=round(float(spearmanr(xs, rs)[0]), 3), CI95=[round(float(np.nanpercentile(bs, 2.5)), 3), round(float(np.nanpercentile(bs, 97.5)), 3)], label='TOO SHORT (5 nights)')
out.update(res)
json.dump(out, open(f'{SD}/exp182_partA_ceiling_results.json', 'w'), indent=1, default=str)
print(json.dumps({k: v for k, v in res.items() if k not in ('trim_primary_knee', 'trim_dec_knee')}, indent=1, default=str)[:7000])
for k in ('trim_primary_knee', 'trim_dec_knee'):
    if k in res: print(k, {a: b for a, b in res[k].items() if a != 'tickets'})
