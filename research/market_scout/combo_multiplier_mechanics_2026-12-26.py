#!/usr/bin/env python3
"""KMS-14: Kalshi combo multiplier mechanics (Dec 26 2026). Read-only.

Sources (all read as files; no DB opened, no API calls, no RFQs):
  data/real_kalshi_combos.jsonl                 fills, legs, leg_grades rows
  data/real_bets/*.json                         receipts (legs fallback, rfq_attempts quote lists)
  research/execution_audit/2026-*.json          graded fills (fill price, fee, posted, wave)
  research/bankroll_scaling/safe_leg_requote_log.jsonl   quote-only RFQ variants + quote lists
  research/forward_tracker/log.jsonl + results.jsonl     pre-tip side asks + settled results

Definitions
  posted_mult      = 1 / prod(side asks)  (fair (a) in execution_audit.py)
  fill/fair prefee = (1 / P) / posted_mult,  P = fill YES price
  fill/fair all-in = (contracts / (cost + fee)) / posted_mult
  maker markup     = 1 / (fill/fair prefee)   (task text calls this "cut = 1/fill_fair")
  side ask         = side_ask, else live_ask, else side-specific no_ask/yes_ask, else ask; never ask_at_place
"""
import json, math, os, glob, random, statistics as st, collections, re
from decimal import Decimal
from datetime import datetime

ROOT = '/workspace/master-betting'
OUT = f'{ROOT}/research/market_scout/combo_multiplier_mechanics_2026-12-26.json'
SEED = 20261226
B = 2000

def fnum(x):
    try:
        if x is None or isinstance(x, bool): return None
        return float(x)
    except Exception:
        return None

def fee_formula_total(C, P):
    return math.ceil(round(0.07 * C * P * (1 - P) * 10000, 6)) / 10000

def fee_formula_percontract(C, P):
    # ceil_to_centicent(P + 0.07 P (1-P)) - P, per contract, times C
    per = math.ceil(round((P + 0.07 * P * (1 - P)) * 10000, 6)) / 10000 - P
    return per * C

def leg_ticker(g):
    return g.get('ticker') or g.get('market_ticker') or g.get('t')

def side_ask(g):
    side = (g.get('side') or '').lower()
    for k in ('side_ask', 'live_ask'):
        v = fnum(g.get(k))
        if v is not None and 0 < v < 1: return v
    if side == 'no':
        v = fnum(g.get('no_ask'))
        if v is not None and 0 < v < 1: return v
    if side == 'yes':
        v = fnum(g.get('yes_ask'))
        if v is not None and 0 < v < 1: return v
    for k in ('ask', 'pool_ask'):
        v = fnum(g.get(k))
        if v is not None and 0 < v < 1: return v
    return None

def gkey(t):
    p = (t or '').split('-')
    return p[1] if len(p) > 1 else None

def series_of(t):
    return (t or '').split('-')[0]

def sport_of_series(s):
    s = s or ''
    if s.startswith('KXNBA'): return 'nba'
    if s.startswith('KXNHL'): return 'nhl'
    if s.startswith('KXNFL'): return 'nfl'
    if s.startswith('KXNCAAMB') or s.startswith('KXNCAAB'): return 'cbb'
    if s.startswith('KXNCAAF'): return 'cfb'
    if s.startswith('KXWNBA'): return 'wnba'
    return 'other'

def pct(xs, q):
    xs = sorted(xs)
    if not xs: return None
    k = (len(xs) - 1) * q
    lo = math.floor(k); hi = math.ceil(k)
    return xs[lo] + (xs[hi] - xs[lo]) * (k - lo)

def cluster_boot(rows, stat, cluster, B=B, seed=SEED):
    """95% cluster bootstrap CI of stat(rows). Returns None if < 3 clusters."""
    groups = collections.defaultdict(list)
    for r in rows: groups[cluster(r)].append(r)
    keys = list(groups)
    if len(keys) < 3: return None
    rng = random.Random(seed)
    vals = []
    for _ in range(B):
        samp = []
        for _ in keys:
            samp.extend(groups[rng.choice(keys)])
        v = stat(samp)
        if v is not None: vals.append(v)
    if not vals: return None
    return [round(pct(vals, 0.025), 4), round(pct(vals, 0.975), 4)]

def med(key):
    return lambda rows: st.median([r[key] for r in rows]) if rows else None

def summ_median(rows, key, cluster):
    xs = [r[key] for r in rows if r.get(key) is not None]
    rr = [r for r in rows if r.get(key) is not None]
    if not xs: return dict(n=0)
    return dict(n=len(xs), n_clusters=len({cluster(r) for r in rr}), median=round(st.median(xs), 4),
                ci95_cluster=cluster_boot(rr, med(key), cluster),
                p25=round(pct(xs, .25), 4), p75=round(pct(xs, .75), 4), min=round(min(xs), 4), max=round(max(xs), 4))

def posted_bucket(m):
    if m is None: return None
    if m < 25: return '<25x'
    if m < 100: return '25-100x'
    if m < 300: return '100-300x'
    if m < 1000: return '300-1000x'
    return '>=1000x'
PB_ORDER = ['<25x', '25-100x', '100-300x', '300-1000x', '>=1000x']

def legs_bucket(n):
    if n is None: return None
    if n <= 5: return '<=5'
    if n <= 10: return '6-10'
    if n <= 20: return '11-20'
    if n <= 40: return '21-40'
    if n <= 70: return '41-70'
    return '>70'
LB_ORDER = ['<=5', '6-10', '11-20', '21-40', '41-70', '>70']

def share_bucket(s):
    if s is None: return None
    if s == 0: return '0'
    if s <= 0.25: return '(0,0.25]'
    if s <= 0.5: return '(0.25,0.5]'
    if s <= 0.75: return '(0.5,0.75]'
    return '(0.75,1]'
SB_ORDER = ['0', '(0,0.25]', '(0.25,0.5]', '(0.5,0.75]', '(0.75,1]']

def spearman(x, y):
    def rank(v):
        order = sorted(range(len(v)), key=lambda i: v[i])
        r = [0.0] * len(v)
        i = 0
        while i < len(v):
            j = i
            while j + 1 < len(v) and v[order[j + 1]] == v[order[i]]: j += 1
            avg = (i + j) / 2 + 1
            for k in range(i, j + 1): r[order[k]] = avg
            i = j + 1
        return r
    if len(x) < 4: return None
    rx, ry = rank(x), rank(y)
    mx, my = st.mean(rx), st.mean(ry)
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    den = math.sqrt(sum((a - mx) ** 2 for a in rx) * sum((b - my) ** 2 for b in ry))
    return num / den if den else None

def ols(X, y):
    """Least squares with intercept. X: list of rows (lists). Returns coefs [b0, b1, ...] and R2."""
    n = len(y); k = len(X[0]) + 1
    A = [[1.0] + list(r) for r in X]
    # normal equations
    M = [[sum(A[i][a] * A[i][b] for i in range(n)) for b in range(k)] for a in range(k)]
    v = [sum(A[i][a] * y[i] for i in range(n)) for a in range(k)]
    # gaussian elimination
    for c in range(k):
        piv = max(range(c, k), key=lambda r: abs(M[r][c]))
        M[c], M[piv] = M[piv], M[c]; v[c], v[piv] = v[piv], v[c]
        if abs(M[c][c]) < 1e-12: return None, None
        for r in range(k):
            if r != c:
                f = M[r][c] / M[c][c]
                for cc in range(c, k): M[r][cc] -= f * M[c][cc]
                v[r] -= f * v[c]
    beta = [v[i] / M[i][i] for i in range(k)]
    yhat = [sum(beta[j] * A[i][j] for j in range(k)) for i in range(n)]
    my = st.mean(y)
    sst = sum((yy - my) ** 2 for yy in y)
    sse = sum((yy - yh) ** 2 for yy, yh in zip(y, yhat))
    return beta, (1 - sse / sst if sst else None)

# ------------------------------------------------------------------ load
combos = [json.loads(l) for l in open(f'{ROOT}/data/real_kalshi_combos.jsonl') if l.strip()]
receipts = {}
for fn in sorted(os.listdir(f'{ROOT}/data/real_bets')):
    if not fn.endswith('.json'): continue
    try: o = json.load(open(f'{ROOT}/data/real_bets/{fn}'))
    except Exception: continue
    if isinstance(o, dict):
        oid = o.get('order_id') or ((o.get('order_ids') or [None])[0])
        if oid: receipts[oid] = (fn, o)

def legs_ok(L):
    return isinstance(L, list) and L and all(isinstance(g, dict) for g in L)

def get_legs(row, oid):
    if legs_ok(row.get('legs')): return row['legs'], 'combos_row'
    if oid in receipts and legs_ok(receipts[oid][1].get('legs')): return receipts[oid][1]['legs'], 'receipt'
    lf = row.get('legs_file') or (receipts.get(oid, (None, {}))[1].get('legs_file'))
    if lf:
        p = lf if lf.startswith('/') else f'{ROOT}/{lf}'
        if os.path.exists(p):
            try:
                x = json.load(open(p))
                L = x if isinstance(x, list) else (x.get('legs') if isinstance(x, dict) else None)
                if legs_ok(L): return L, 'legs_file'
            except Exception:
                pass
    return None, None

audit = []
for f in sorted(glob.glob(f'{ROOT}/research/execution_audit/2026-*.json')):
    if 'leg_grades' in f: continue
    for d in json.load(open(f)).get('fills', []):
        audit.append(d)

fills = []
seen_oids = set()
for d in audit:
    row = combos[d['line'] - 1]
    oid = d.get('order_id')
    legs, lsrc = get_legs(row, oid)
    fills.append(dict(d, legs=legs, legs_src=lsrc, audited=True, row=row))
    if oid: seen_oids.add(oid)
# later unaudited combo fills
later = []
for i, o in enumerate(combos):
    if o.get('event') not in ('combo_fill', 'accept_fill', 'combo_placed'): continue
    oid = o.get('order_id')
    if not oid or oid in seen_oids: continue
    fl = o.get('fills')
    if not (isinstance(fl, list) and fl): continue
    posted = fnum(o.get('posted_mult'))
    legs, lsrc = get_legs(o, oid)
    if posted is None and legs:
        asks = [side_ask(g) for g in legs]
        if all(a for a in asks): posted = 1 / math.prod(asks)
    C = sum(fnum(f.get('count_fp')) or 0 for f in fl)
    cost = sum((fnum(f.get('count_fp')) or 0) * (fnum(f.get('yes_price_dollars')) or 0) for f in fl)
    fee = sum(fnum(f.get('fee_cost')) or 0 for f in fl)
    P = cost / C if C else None
    if not (P and posted and C):
        later.append(dict(line=i + 1, tag=o.get('tag'), why='missing price/posted/contracts', placer=o.get('placer')))
        continue
    stake = cost + fee
    d = dict(line=i + 1, slate_date=o.get('slate_date'), wave=f"{o.get('slate_date')}|{o.get('placer') or o.get('source')}",
             source=o.get('placer') or o.get('source'), tag=o.get('tag') or o.get('ticket'), order_id=oid,
             ts_pt=o.get('ts_pt'), n_legs=o.get('n_legs') or (len(legs) if legs else None), contracts=C, fill_price=P,
             cost=cost, fee=fee, stake_allin=stake, posted_mult=posted, credible=True,
             allin_mult=C / stake, fill_fair_a=(C / stake) / posted, fill_fair_a_prefee=(1 / P) / posted,
             fee_formula=fee_formula_total(C, P), placer=o.get('placer'))
    fills.append(dict(d, legs=legs, legs_src=lsrc, audited=False, row=o))
    seen_oids.add(oid)

F = []
excluded_untracked = []
for d in fills:
    if not d.get('credible', True): continue
    if (d.get('placer') or (d.get('row') or {}).get('placer')) == 'unknown' or str(d.get('tag') or '').startswith(('untracked', 'blaine_manual')):
        excluded_untracked.append(dict(line=d['line'], tag=d.get('tag'))); continue
    if d.get('fill_fair_a') is None or d.get('posted_mult') is None: continue
    legs = d.get('legs') or []
    asks = [side_ask(g) for g in legs] if legs else []
    ok_asks = bool(asks) and all(a is not None for a in asks)
    posted_legs = 1 / math.prod(asks) if ok_asks else None
    safe = [a for a in asks if a is not None and 0.92 <= a <= 0.99]
    sports = collections.Counter(sport_of_series(series_of(leg_ticker(g))) for g in legs)
    prot = sum(1 for g in legs if 'PROT' in (leg_ticker(g) or ''))
    r = dict(row=d.get('row'), line=d['line'], tag=d.get('tag'), slate_date=d.get('slate_date'), wave=d.get('wave'), source=d.get('source'),
             audited=d['audited'], order_id=d.get('order_id'), ts_pt=d.get('ts_pt'),
             n_legs=d.get('n_legs') or (len(legs) or None), n_legs_listed=len(legs) or None,
             P=d.get('fill_price'), contracts=d.get('contracts'), cost=d.get('cost'), fee=d.get('fee'),
             stake=d.get('stake_allin'), posted=d.get('posted_mult'), posted_from_legs=posted_legs,
             ff_allin=d.get('fill_fair_a'), ff_prefee=d.get('fill_fair_a_prefee'),
             safe_share=(len(safe) / len(asks)) if ok_asks else None,
             mean_leg_ask=(st.mean(asks) if ok_asks else None),
             prot_share=(prot / len(legs)) if legs else None,
             sports=dict(sports), n_sports=len([s for s in sports if s != 'other']),
             placer=d.get('placer') or (d.get('row') or {}).get('placer'))
    r['markup_prefee'] = 1 / r['ff_prefee'] if r['ff_prefee'] else None
    r['pb'] = posted_bucket(r['posted'])
    r['lb'] = legs_bucket(r['n_legs'])
    r['sb'] = share_bucket(r['safe_share'])
    F.append(r)

res = dict(generated_pt=datetime.now().astimezone().isoformat(timespec='seconds'),
           note='Descriptive analysis of already-logged fills and quotes (not a preregistered confirmatory test). Read-only.',
           definitions=__doc__)

# ------------------------------------------------------------------ Q1 fills
wc = lambda r: r['wave']
q1 = dict(n_fills=len(F), n_audited=sum(1 for r in F if r['audited']), n_later_unaudited=sum(1 for r in F if not r['audited']),
          later_skipped=later, excluded_untracked=excluded_untracked, n_with_leg_asks=sum(1 for r in F if r['safe_share'] is not None),
          legs_src=dict(collections.Counter(d.get('legs_src') for d in fills)))
chk = [abs(r['posted_from_legs'] / r['posted'] - 1) for r in F if r['posted_from_legs'] and r['posted']]
q1['posted_vs_side_ask_product'] = dict(n=len(chk), median_abs_rel=round(st.median(chk), 5) if chk else None,
                                       n_within_2pct=sum(1 for x in chk if x < 0.02), n_over_5pct=sum(1 for x in chk if x > 0.05))
q1['overall'] = dict(allin=summ_median(F, 'ff_allin', wc), prefee=summ_median(F, 'ff_prefee', wc))
q1['by_posted_bucket'] = {b: dict(allin=summ_median([r for r in F if r['pb'] == b], 'ff_allin', wc),
                                 prefee=summ_median([r for r in F if r['pb'] == b], 'ff_prefee', wc),
                                 median_legs=st.median([r['n_legs'] for r in F if r['pb'] == b and r['n_legs']]) if any(r['pb'] == b and r['n_legs'] for r in F) else None)
                          for b in PB_ORDER}
q1['by_leg_count'] = {b: dict(allin=summ_median([r for r in F if r['lb'] == b], 'ff_allin', wc),
                             prefee=summ_median([r for r in F if r['lb'] == b], 'ff_prefee', wc),
                             median_posted=st.median([r['posted'] for r in F if r['lb'] == b]) if any(r['lb'] == b for r in F) else None)
                      for b in LB_ORDER}
q1['by_safe_share'] = {b: dict(allin=summ_median([r for r in F if r['sb'] == b], 'ff_allin', wc),
                              prefee=summ_median([r for r in F if r['sb'] == b], 'ff_prefee', wc),
                              median_posted=st.median([r['posted'] for r in F if r['sb'] == b]) if any(r['sb'] == b for r in F) else None,
                              median_legs=st.median([r['n_legs'] for r in F if r['sb'] == b and r['n_legs']]) if any(r['sb'] == b and r['n_legs'] for r in F) else None)
                       for b in SB_ORDER}
# safe share within posted bucket
q1['safe_share_within_posted'] = {}
for pb in PB_ORDER:
    sub = [r for r in F if r['pb'] == pb and r['safe_share'] is not None]
    if len(sub) < 4: continue
    m = st.median([r['safe_share'] for r in sub])
    lo = [r for r in sub if r['safe_share'] <= m]; hi = [r for r in sub if r['safe_share'] > m]
    q1['safe_share_within_posted'][pb] = dict(n=len(sub), split_at_median_share=round(m, 3),
        low_share=summ_median(lo, 'ff_allin', wc), high_share=summ_median(hi, 'ff_allin', wc),
        spearman_share_vs_ff=round(spearman([r['safe_share'] for r in sub], [r['ff_allin'] for r in sub]) or 0, 3))
# leg count within posted bucket
q1['leg_count_within_posted'] = {}
for pb in PB_ORDER:
    sub = [r for r in F if r['pb'] == pb and r['n_legs']]
    if len(sub) < 4: continue
    m = st.median([r['n_legs'] for r in sub])
    lo = [r for r in sub if r['n_legs'] <= m]; hi = [r for r in sub if r['n_legs'] > m]
    q1['leg_count_within_posted'][pb] = dict(n=len(sub), split_at_median_legs=m,
        fewer_legs=summ_median(lo, 'ff_allin', wc), more_legs=summ_median(hi, 'ff_allin', wc),
        spearman_legs_vs_ff=round(spearman([r['n_legs'] for r in sub], [r['ff_allin'] for r in sub]) or 0, 3))
sub = [r for r in F if r['n_legs'] and r['posted'] and r['ff_allin'] and r['ff_allin'] > 0]
ys = [math.log(r['ff_allin']) for r in sub]
b1, r2a = ols([[math.log(r['posted'])] for r in sub], ys)
b2, r2b = ols([[math.log(r['n_legs'])] for r in sub], ys)
b3, r2c = ols([[math.log(r['posted']), math.log(r['n_legs'])] for r in sub], ys)
sub2 = [r for r in sub if r['safe_share'] is not None]
ys2 = [math.log(r['ff_allin']) for r in sub2]
b4, r2d = ols([[math.log(r['posted']), math.log(r['n_legs']), r['safe_share']] for r in sub2], ys2)
# cluster bootstrap of coefficients by wave
def coef_boot(rows, cols, idx):
    def stat(s):
        b, _ = ols([[c(r) for c in cols] for r in s], [math.log(r['ff_allin']) for r in s])
        return b[idx] if b else None
    return cluster_boot(rows, stat, wc, B=1000)
cols3 = [lambda r: math.log(r['posted']), lambda r: math.log(r['n_legs']), lambda r: r['safe_share']]
q1['regression_log_ff_allin'] = dict(
    n=len(sub),
    spearman_posted_vs_ff=round(spearman([r['posted'] for r in sub], [r['ff_allin'] for r in sub]), 3),
    spearman_legs_vs_ff=round(spearman([r['n_legs'] for r in sub], [r['ff_allin'] for r in sub]), 3),
    spearman_posted_vs_legs=round(spearman([r['posted'] for r in sub], [r['n_legs'] for r in sub]), 3),
    spearman_safe_share_vs_ff=round(spearman([r['safe_share'] for r in sub2], [r['ff_allin'] for r in sub2]), 3),
    only_log_posted=dict(coef=round(b1[1], 4), r2=round(r2a, 3)),
    only_log_legs=dict(coef=round(b2[1], 4), r2=round(r2b, 3)),
    log_posted_plus_log_legs=dict(coef_log_posted=round(b3[1], 4), coef_log_legs=round(b3[2], 4), r2=round(r2c, 3)),
    plus_safe_share=dict(n=len(sub2), coef_log_posted=round(b4[1], 4), coef_log_legs=round(b4[2], 4), coef_safe_share=round(b4[3], 4), r2=round(r2d, 3),
                         ci_log_posted=coef_boot(sub2, cols3, 1), ci_log_legs=coef_boot(sub2, cols3, 2), ci_safe_share=coef_boot(sub2, cols3, 3)),
)
# PROT share
prot_rows = [r for r in F if r['prot_share'] is not None]
q1['prot'] = dict(
    all_prot=summ_median([r for r in prot_rows if r['prot_share'] == 1], 'ff_allin', wc),
    some_prot=summ_median([r for r in prot_rows if 0 < r['prot_share'] < 1], 'ff_allin', wc),
    no_prot=summ_median([r for r in prot_rows if r['prot_share'] == 0], 'ff_allin', wc))
q1['prot_by_posted'] = {pb: dict(all_prot=summ_median([r for r in prot_rows if r['pb'] == pb and r['prot_share'] == 1], 'ff_allin', wc),
                                not_all_prot=summ_median([r for r in prot_rows if r['pb'] == pb and r['prot_share'] < 1], 'ff_allin', wc))
                        for pb in PB_ORDER}
res['q1_fills'] = q1

# ------------------------------------------------------------------ fees
fee_rows = []
for r in F:
    if r['fee'] is None or not r['contracts'] or not r['P']: continue
    C, P, fee = r['contracts'], r['P'], r['fee']
    ft = fee_formula_total(C, P)
    fp = fee_formula_percontract(C, P)
    fee_rows.append(dict(tag=r['tag'], P=P, C=C, fee=fee, formula_total=ft, formula_percontract=fp,
                         diff_total=fee - ft, diff_percontract=fee - fp,
                         fee_pct_of_premium=fee / (C * P), raw_rate=0.07 * (1 - P),
                         stake=r['stake'], fee_pct_of_stake=(fee / r['stake']) if r['stake'] else None))
def pbucket_price(P):
    if P < 0.001: return '<0.001'
    if P < 0.002: return '0.001-0.002'
    if P < 0.005: return '0.002-0.005'
    if P < 0.01: return '0.005-0.01'
    if P < 0.05: return '0.01-0.05'
    if P < 0.2: return '0.05-0.20'
    return '>=0.20'
fees = dict(n=len(fee_rows))
fees['match_total_formula_within_0.0001'] = sum(1 for x in fee_rows if abs(x['diff_total']) <= 0.00011)
fees['match_percontract_formula_within_0.0001'] = sum(1 for x in fee_rows if abs(x['diff_percontract']) <= 0.00011)
fees['by_fill_price'] = {}
for b in ['<0.001', '0.001-0.002', '0.002-0.005', '0.005-0.01', '0.01-0.05', '0.05-0.20', '>=0.20']:
    sub = [x for x in fee_rows if pbucket_price(x['P']) == b]
    if not sub: continue
    fees['by_fill_price'][b] = dict(n=len(sub), median_fee_pct_of_premium=round(st.median([x['fee_pct_of_premium'] for x in sub]), 4),
        median_raw_rate_0p07x1mP=round(st.median([x['raw_rate'] for x in sub]), 4),
        median_fee_pct_of_stake=round(st.median([x['fee_pct_of_stake'] for x in sub if x['fee_pct_of_stake'] is not None]), 4),
        max_abs_diff_vs_total_formula=round(max(abs(x['diff_total']) for x in sub), 6),
        median_contracts=st.median([x['C'] for x in sub]))
worst = sorted(fee_rows, key=lambda x: -abs(x['diff_total']))[:5]
fees['largest_abs_diff_vs_total_formula'] = [dict(tag=x['tag'], P=x['P'], C=x['C'], fee=round(x['fee'], 6), formula=round(x['formula_total'], 6), diff=round(x['diff_total'], 6)) for x in worst]
fees['min_fee_observed'] = round(min(x['fee'] for x in fee_rows), 6) if fee_rows else None
fees['smallest_contract_counts'] = sorted(round(x['C'], 2) for x in fee_rows)[:8]
res['q1_fees'] = fees

# ------------------------------------------------------------------ Q2 ticks
def dec_places_nonzero(x):
    d = Decimal(str(x)).normalize()
    s = format(d, 'f')
    if '.' not in s: return 0
    return len(s.split('.')[1].rstrip('0'))

def on_grid(x, step):
    x = Decimal(str(x)).quantize(Decimal('0.000001'))
    return (x / Decimal(step)) == (x / Decimal(step)).to_integral_value()

tick_obs = []  # (price, source)
for o in combos:
    for f in o.get('fills') or []:
        if isinstance(f, dict) and f.get('yes_price_dollars') not in (None, ''):
            tick_obs.append((float(f['yes_price_dollars']), 'fill_yes_price_dollars'))
    q = o.get('chosen_quote')
    if isinstance(q, dict) and q.get('no_bid_dollars') not in (None, ''):
        tick_obs.append((float(Decimal(1) - Decimal(str(q['no_bid_dollars']))), 'chosen_quote_1_minus_no_bid'))
    for a in o.get('rfq_attempts') or []:
        for qq in a.get('quotes') or []:
            if isinstance(qq, dict) and fnum(qq.get('yes_price')) is not None:
                tick_obs.append((round(float(qq['yes_price']), 6), 'combos_rfq_attempt_quote'))
for fn, o in receipts.values():
    for a in o.get('rfq_attempts') or []:
        for qq in a.get('quotes') or []:
            if isinstance(qq, dict) and fnum(qq.get('yes_price')) is not None:
                tick_obs.append((round(float(qq['yes_price']), 6), 'receipt_rfq_attempt_quote'))
req = [json.loads(l) for l in open(f'{ROOT}/research/bankroll_scaling/safe_leg_requote_log.jsonl') if l.strip()]
for o in req:
    for k in ('quotes',):
        for qq in o.get(k) or []:
            if isinstance(qq, dict) and qq.get('no_bid_dollars') not in (None, ''):
                tick_obs.append((float(Decimal(1) - Decimal(str(qq['no_bid_dollars']))), 'requote_quote_1_minus_no_bid'))
    for qq in o.get('yes_quotes') or []:
        if isinstance(qq, (int, float)): tick_obs.append((round(float(qq), 6), 'requote_yes_quotes'))
    for k in ('best_yes', 'best_yes_price', 'fill_yes_price'):
        if isinstance(o.get(k), (int, float)) and 0 < o[k] < 1:
            tick_obs.append((round(float(o[k]), 6), 'requote_' + k))
    if isinstance(o.get('best'), list):
        for b in o['best']:
            if isinstance(b, dict) and isinstance(b.get('y'), (int, float)) and 0 < b['y'] < 1:
                tick_obs.append((round(float(b['y']), 6), 'requote_skip_best_y'))
    s = o.get('sets')
    if s:
        for it in (s if isinstance(s, list) else list(s.values())):
            for k in ('best_yes', 'best_yes_price'):
                if isinstance(it.get(k), (int, float)): tick_obs.append((round(float(it[k]), 6), 'requote_sets_' + k))

tick = dict(n_observations=len(tick_obs), by_source=dict(collections.Counter(s for _, s in tick_obs)))
bands = [(0, 0.01), (0.01, 0.05), (0.05, 0.10), (0.10, 0.20), (0.20, 1.0)]
tick['grid_by_price_band'] = {}
for lo, hi in bands:
    sub = [p for p, s in tick_obs if lo <= p < hi and p < 0.99]
    fills_sub = [p for p, s in tick_obs if lo <= p < hi and s == 'fill_yes_price_dollars']
    off001 = sorted({round(p, 4) for p in sub if not on_grid(p, '0.001')})
    tick['grid_by_price_band'][f'[{lo},{hi})'] = dict(n=len(sub), n_fills=len(fills_sub),
        share_on_0p0001=round(sum(on_grid(p, '0.0001') for p in sub) / len(sub), 4) if sub else None,
        share_on_0p001=round(sum(on_grid(p, '0.001') for p in sub) / len(sub), 4) if sub else None,
        share_on_0p01=round(sum(on_grid(p, '0.01') for p in sub) / len(sub), 4) if sub else None,
        fills_share_on_0p001=round(sum(on_grid(p, '0.001') for p in fills_sub) / len(fills_sub), 4) if fills_sub else None,
        distinct_off_0p001_grid=off001[:40], n_off_0p001=sum(1 for p in sub if not on_grid(p, '0.001')))
# junk quotes at 0.999
tick['quotes_at_or_above_0p99'] = sum(1 for p, s in tick_obs if p >= 0.99)
# cliffs: one tick step
def tick_at(P):
    return 0.0001 if P < 0.01 else 0.001
cliffs = []
for M in [10, 25, 50, 100, 250, 500, 1000, 1250, 1667, 2500]:
    P = 1 / M
    t = tick_at(P)
    # snap to grid
    Pg = round(round(P / t) * t, 4)
    if Pg <= 0: Pg = t
    cliffs.append(dict(target_mult=M, price=round(P, 5), tick=t,
                       mult_at_grid=round(1 / Pg, 2),
                       one_tick_worse_price=round(Pg + t, 4), mult_one_tick_worse=round(1 / (Pg + t), 2),
                       one_tick_better_price=round(Pg - t, 4) if Pg - t > 0 else None,
                       mult_one_tick_better=round(1 / (Pg - t), 2) if Pg - t > 0 else None,
                       pct_mult_lost_one_tick_worse=round(1 - (1 / (Pg + t)) / (1 / Pg), 4),
                       pct_mult_gained_one_tick_better=round((1 / (Pg - t)) / (1 / Pg) - 1, 4) if Pg - t > 0 else None))
tick['cliffs'] = cliffs
# boundary at 0.01 (100x): tick changes from 0.0001 to 0.001
tick['boundary_note'] = 'Observed grid: prices below $0.01 move in $0.0001 steps; prices at/above $0.01 move in $0.001 steps (see grid_by_price_band).'
# fractional contracts
cfp = collections.Counter()
for o in combos:
    for f in o.get('fills') or []:
        if isinstance(f, dict) and f.get('count_fp') is not None:
            c = float(f['count_fp'])
            cfp['fractional' if abs(c - round(c)) > 1e-9 else 'whole'] += 1
tick['count_fp'] = dict(cfp)
# minimum cost: distribution of gross cost and stake
stakes = [r['stake'] for r in F if r['stake']]
tick['stake_allin'] = dict(n=len(stakes), min=round(min(stakes), 4), p10=round(pct(stakes, .1), 4), median=round(st.median(stakes), 4), max=round(max(stakes), 4))
costs = [r['cost'] for r in F if r['cost']]
tick['gross_cost'] = dict(n=len(costs), min=round(min(costs), 4), median=round(st.median(costs), 4), max=round(max(costs), 4))
# contracts * price consistency: is cost rounded?
res['q2_ticks'] = tick


# ------------------------------------------------------------------ quote rounds (quote-only + fills)
def parse_legs(legs, legdict=None):
    if isinstance(legs, dict): legs = list(legs.values())
    if not isinstance(legs, list): return None
    out = []
    for g in legs:
        if isinstance(g, str):
            if legdict and g in legdict and isinstance(legdict[g], dict):
                d = legdict[g]
                out.append(dict(t=d.get('ticker') or g, side=(d.get('side') or '').lower() or None, a=side_ask(d)))
            else:
                out.append(dict(t=g, side=None, a=None))
            continue
        if not isinstance(g, dict): return None
        t = leg_ticker(g)
        out.append(dict(t=t, side=(g.get('side') or '').lower() or None, a=side_ask(g)))
    return out

q_by_tag = collections.defaultdict(list)
for o in req:
    src = o.get('source'); ts = o.get('ts_pt')
    if isinstance(o.get('best_yes'), (int, float)) and 0 < o['best_yes'] < 1:
        if o.get('tag'):
            q_by_tag[(src, o['tag'])].append(dict(y=round(o['best_yes'], 6), ts=ts, nq=o.get('n_quotes'), rfq=o.get('rfq'), kind='best_yes'))
    if o.get('event') == 'skip' and isinstance(o.get('best'), list):
        for b in o['best']:
            if isinstance(b, dict) and isinstance(b.get('y'), (int, float)) and 0 < b['y'] < 1:
                q_by_tag[(src, b.get('tag'))].append(dict(y=round(b['y'], 6), ts=ts, nq=None, rfq=None, kind='skip'))
    if isinstance(o.get('fill_yes_price'), (int, float)) and 0 < o['fill_yes_price'] < 1 and o.get('tag'):
        q_by_tag[(src, o['tag'])].append(dict(y=round(o['fill_yes_price'], 6), ts=ts, nq=o.get('n_quotes'), rfq=o.get('rfq'), kind='fill'))

variants = []
for o in req:
    legs = o.get('legs')
    ld = legs if isinstance(legs, dict) else None
    src = o.get('source')
    if o.get('sets'):
        s = o['sets']
        items = s if isinstance(s, list) else list(s.values())
        for it in items:
            asks = it.get('asks') or {}
            LL = []
            for x in it.get('legs') or []:
                if ld and x in ld:
                    d = ld[x]; LL.append(dict(t=d.get('ticker'), side=(d.get('side') or '').lower() or None, a=side_ask(d)))
                else:
                    LL.append(dict(t=x, side=None, a=fnum(asks.get(x))))
            y = it.get('best_yes', it.get('best_yes_price'))
            if isinstance(y, (int, float)) and 0 < y < 1:
                variants.append(dict(src=src, session=src, tag=it.get('tag'), L=LL, pm=it.get('posted_mult'),
                                     quotes=[dict(y=round(y, 6), ts=o.get('ts_pt'), nq=it.get('n_quotes'), rfq=it.get('rfq'), kind='set')], ts=o.get('ts_pt')))
        continue
    L = parse_legs(legs, ld)
    if not L or not o.get('tag'): continue
    qs = list(q_by_tag.get((src, o['tag']), []))
    if isinstance(o.get('best_yes'), (int, float)) and 0 < o['best_yes'] < 1:
        qs.append(dict(y=round(o['best_yes'], 6), ts=o.get('ts_pt'), nq=o.get('n_quotes'), rfq=o.get('rfq'), kind='self'))
    variants.append(dict(src=src, session=src.replace('_PLACE', ''), tag=o['tag'], L=L, pm=o.get('posted_mult'), quotes=qs, ts=o.get('ts_pt')))

# fill in missing leg asks from the same ticker in the same session/day (asks move; same-day only)
day_map = collections.defaultdict(lambda: collections.defaultdict(set))
def day_of(sess):
    m = re.match(r'(nov|dec)(\d\d)', sess or '')
    return m.group(0) if m else sess
for v in variants:
    for x in v['L']:
        if x['a'] is not None: day_map[day_of(v['session'])][x['t']].add(round(x['a'], 4))
for r in F:
    legs, _ = get_legs(r['row'], r['order_id'])
    sd = r['slate_date'] or ''
    dd = None
    m = re.match(r'2026-(\d\d)-(\d\d)', sd)
    if m: dd = ('nov' if m.group(1) == '11' else 'dec') + m.group(2)
    for g in legs or []:
        a = side_ask(g)
        if a is not None and dd: day_map[dd][leg_ticker(g)].add(round(a, 4))
filled_from_map = 0
for v in variants:
    dm = day_map[day_of(v['session'])]
    for x in v['L']:
        if x['a'] is None and len(dm.get(x['t'], ())) == 1:
            x['a'] = next(iter(dm[x['t']])); filled_from_map += 1

# collapse to unique (session, leg set)
U = {}
for v in variants:
    if not v['quotes']: continue
    key = (v['session'], frozenset(x['t'] for x in v['L']))
    u = U.setdefault(key, dict(session=v['session'], legs={}, quotes=[], nq=[], pm=[], tags=set(), kind='quote'))
    for x in v['L']:
        cur = u['legs'].get(x['t'])
        if cur is None or (cur['a'] is None and x['a'] is not None):
            u['legs'][x['t']] = dict(x)
    u['quotes'] += [q['y'] for q in v['quotes']]
    u['nq'] += [q['nq'] for q in v['quotes'] if isinstance(q.get('nq'), (int, float))]
    if v['pm']: u['pm'].append(v['pm'])
    u['tags'].add(str(v['tag']))

QR = []
for (sess, ks), u in U.items():
    asks = [x['a'] for x in u['legs'].values()]
    allk = all(a is not None for a in asks)
    posted = 1 / math.prod(asks) if allk else (st.median(u['pm']) if u['pm'] else None)
    if not posted: continue
    y = min(u['quotes'])
    safe = sum(1 for a in asks if a is not None and 0.92 <= a <= 0.99)
    QR.append(dict(session=sess, n_legs=len(ks), posted=posted, posted_src='asks' if allk else 'logged',
                   y=y, ff_prefee=(1 / y) / posted, safe_share=(safe / len(asks)) if allk else None,
                   n_quotes=max(u['nq']) if u['nq'] else None, tags=sorted(u['tags']), pb=posted_bucket(posted)))
sc = lambda r: r['session']
q1q = dict(n_unique_quoted_leg_sets=len(QR), filled_missing_asks_from_same_day_ticker=filled_from_map,
           overall_prefee=summ_median(QR, 'ff_prefee', sc),
           by_posted_bucket={b: summ_median([r for r in QR if r['pb'] == b], 'ff_prefee', sc) for b in PB_ORDER},
           by_safe_share={b: dict(summ_median([r for r in QR if share_bucket(r['safe_share']) == b], 'ff_prefee', sc),
                                  median_posted=(st.median([r['posted'] for r in QR if share_bucket(r['safe_share']) == b]) if any(share_bucket(r['safe_share']) == b for r in QR) else None))
                          for b in SB_ORDER})
res['q1_quote_rounds'] = q1q

# ------------------------------------------------------------------ competing quotes and shopping
shop = []
for o in req:
    qs = o.get('quotes')
    if isinstance(qs, list) and qs and isinstance(qs[0], dict):
        arr = []
        for q in qs:
            if q.get('no_bid_dollars') in (None, ''): continue
            y = float(Decimal(1) - Decimal(str(q['no_bid_dollars'])))
            if 0 < y < 0.99: arr.append((q.get('created_ts'), y))
        if len(arr) >= 2:
            arr.sort(key=lambda x: str(x[0]))
            ys = [y for _, y in arr]
            shop.append(dict(src='requote_log:' + str(o.get('source')), tag=o.get('tag'), posted=o.get('posted_mult'), n=len(arr),
                             first_y=arr[0][1], best_y=min(ys), median_y=st.median(ys), worst_y=max(ys),
                             best_vs_first_mult_gain=(arr[0][1] / min(ys)) - 1,
                             best_vs_median_mult_gain=(st.median(ys) / min(ys)) - 1,
                             best_vs_second_mult_gain=(sorted(ys)[1] / min(ys)) - 1))
for fn, o in receipts.values():
    for a in o.get('rfq_attempts') or []:
        ys = [round(float(q['yes_price']), 6) for q in a.get('quotes') or [] if isinstance(q, dict) and fnum(q.get('yes_price')) is not None]
        ys = [y for y in ys if 0 < y < 0.99]
        if len(ys) >= 2:
            shop.append(dict(src='receipt:' + fn, tag=o.get('tag'), posted=o.get('posted_mult'), n=len(ys),
                             first_y=None, best_y=min(ys), median_y=st.median(ys), worst_y=max(ys),
                             best_vs_first_mult_gain=None, best_vs_median_mult_gain=(st.median(ys) / min(ys)) - 1,
                             best_vs_second_mult_gain=(sorted(ys)[1] / min(ys)) - 1,
                             filled_y=o.get('yes_price')))
for s in shop: s['pb'] = posted_bucket(fnum(s['posted']))
def nqb(n):
    if n <= 3: return '2-3'
    if n <= 5: return '4-5'
    if n <= 7: return '6-7'
    return '8+'
qs_stats = dict(n_rfqs_with_quote_lists=len(shop), by_source=dict(collections.Counter(s['src'].split(':')[0] for s in shop)),
                note='Quote lists carry no maker identity (only rfq_creator_id, which is us), so n_quotes = number of quotes received, a proxy for competing quotes, not distinct makers. Receipt lists are sorted best-first, so first-in-time is only known for requote-log lists that carry created_ts.')
qs_stats['best_vs_median_mult_gain'] = summ_median(shop, 'best_vs_median_mult_gain', lambda s: s['src'])
timed = [s for s in shop if s.get('best_vs_first_mult_gain') is not None]
qs_stats['best_vs_first_in_time_mult_gain'] = summ_median(timed, 'best_vs_first_mult_gain', lambda s: s['src'])
qs_stats['share_first_in_time_was_best'] = round(sum(1 for s in timed if abs(s['first_y'] - s['best_y']) < 1e-9) / len(timed), 3) if timed else None
qs_stats['best_vs_second_best_mult_gain'] = summ_median(shop, 'best_vs_second_mult_gain', lambda s: s['src'])
qs_stats['best_vs_second_by_posted_bucket'] = {b: summ_median([s for s in shop if s['pb'] == b], 'best_vs_second_mult_gain', lambda s: s['src']) for b in PB_ORDER}
qs_stats['by_n_quotes'] = {b: dict(best_vs_median=summ_median([s for s in shop if nqb(s['n']) == b], 'best_vs_median_mult_gain', lambda s: s['src']),
                                  n_quotes_median=st.median([s['n'] for s in shop if nqb(s['n']) == b]) if any(nqb(s['n']) == b for s in shop) else None)
                          for b in ['2-3', '4-5', '6-7', '8+']}
qs_stats['by_posted_bucket'] = {b: summ_median([s for s in shop if s['pb'] == b], 'best_vs_median_mult_gain', lambda s: s['src']) for b in PB_ORDER}
# n_quotes vs quote/fair on quote rounds
nqr = [r for r in QR if r['n_quotes']]
qs_stats['quote_rounds_with_n_quotes'] = len(nqr)
qs_stats['spearman_n_quotes_vs_quote_fair_prefee'] = round(spearman([r['n_quotes'] for r in nqr], [r['ff_prefee'] for r in nqr]) or 0, 3) if len(nqr) >= 4 else None
qs_stats['quote_fair_by_n_quotes'] = {b: summ_median([r for r in nqr if nqb(r['n_quotes']) == b], 'ff_prefee', sc) for b in ['2-3', '4-5', '6-7', '8+']}
# requotes of the same tag over time: first vs best
bytag = collections.defaultdict(list)
for o in req:
    src = o.get('source')
    if isinstance(o.get('best_yes'), (int, float)) and 0 < o['best_yes'] < 1 and o.get('tag') and o.get('ts_pt'):
        bytag[(src, o['tag'])].append((o['ts_pt'], round(o['best_yes'], 6), o.get('rfq')))
    if o.get('event') == 'skip' and isinstance(o.get('best'), list) and o.get('ts_pt'):
        for b in o['best']:
            if isinstance(b, dict) and isinstance(b.get('y'), (int, float)) and 0 < b['y'] < 1:
                bytag[(src, b.get('tag'))].append((o['ts_pt'], round(b['y'], 6), None))
rep = []
for k, v in bytag.items():
    v = sorted(set(v))
    if len({x[0] for x in v}) < 2: continue
    rfqs = {x[2] for x in v if x[2]}
    first = v[0][1]; best = min(x[1] for x in v)
    rep.append(dict(src=k[0], tag=k[1], n_obs=len(v), n_rfqs=len(rfqs), first=first, best=best, gain=first / best - 1,
                    changed=abs(first - best) > 1e-9))
qs_stats['repeat_quotes_same_tag'] = dict(n_tags=len(rep), n_improved=sum(1 for r in rep if r['changed']),
                                         median_gain_first_to_best=round(st.median([r['gain'] for r in rep]), 4) if rep else None,
                                         max_gain=round(max([r['gain'] for r in rep]), 4) if rep else None,
                                         examples=[r for r in sorted(rep, key=lambda r: -r['gain'])[:6]])
res['q1_quotes_shopping'] = qs_stats

# ------------------------------------------------------------------ Q3 marginal lift of added legs
def sport_g(t):
    return sport_of_series(series_of(t))

def base_bucket(m):
    if m < 25: return '<25x'
    if m < 100: return '25-100x'
    if m < 500: return '100-500x'
    return '>=500x'
BB = ['<25x', '25-100x', '100-500x', '>=500x']

def relation(base_legs, added):
    bg = {gkey(t) for t in base_legs}
    bs = {sport_g(t) for t in base_legs}
    rels = set()
    for t in added:
        if gkey(t) in bg: rels.add('same_game')
        elif sport_g(t) in bs: rels.add('cross_game_same_sport')
        else: rels.add('cross_sport')
    return rels.pop() if len(rels) == 1 else 'mixed'

def ask_band(asks):
    if all(0.92 <= a <= 0.99 for a in asks): return '92-99c'
    if all(a >= 0.90 for a in asks): return '90-99c_incl_90-92'
    if all(a >= 0.85 for a in asks): return '85-92c_mixed'
    return '<85c_or_mixed'

def posted_of(u):
    asks = [x['a'] for x in u['legs'].values()]
    if all(a is not None for a in asks): return 1 / math.prod(asks), 'asks'
    if u['pm']: return st.median(u['pm']), 'logged'
    return None, None

PAIRS = []
by_sess = collections.defaultdict(list)
for k in U: by_sess[k[0]].append(k)
for sess, keys in by_sess.items():
    for ka in keys:
        for kb in keys:
            A, Bs = ka[1], kb[1]
            if not (A < Bs): continue
            add = Bs - A
            if len(add) > 4: continue
            ua, ub = U[ka], U[kb]
            pa, _ = posted_of(ua); pb, _ = posted_of(ub)
            if not pa or not pb: continue
            aasks = [ub['legs'][t]['a'] for t in add]
            inferred = False
            if any(a is None for a in aasks):
                if len(add) == 1 and pb > 0:
                    aasks = [pa / pb]; inferred = True
                else:
                    continue
            qa, qb = min(ua['quotes']), min(ub['quotes'])
            theo = pb / pa
            real = qa / qb
            PAIRS.append(dict(kind='quote', session=sess, base_n=len(A), ext_n=len(Bs), n_added=len(add), added=sorted(add),
                              added_asks=[round(a, 4) for a in aasks], inferred_ask=inferred,
                              base_posted=pa, ext_posted=pb, base_mult=1 / qa, ext_mult=1 / qb,
                              theo_lift=theo, real_lift=real, retention=real / theo,
                              relation=relation(A, add), base_bucket=base_bucket(pa), ask_band=ask_band(aasks),
                              base_tags=sorted(ua['tags']), ext_tags=sorted(ub['tags']),
                              base_ff=qa and (1 / qa) / pa, ext_ff=(1 / qb) / pb))
# filled tickets: nested leg sets (same slate), realized = all-in multiple
FS = []
for r in F:
    legs, _ = get_legs(r['row'], r['order_id'])
    if not legs: continue
    lm = {}
    for g in legs:
        lm[(leg_ticker(g), (g.get('side') or '').lower())] = side_ask(g)
    FS.append(dict(r=r, legs=lm))
for i, a in enumerate(FS):
    for j, b in enumerate(FS):
        if i == j or a['r']['slate_date'] != b['r']['slate_date']: continue
        A = set(a['legs']); Bs = set(b['legs'])
        if not (A < Bs) or len(Bs - A) > 4: continue
        add = Bs - A
        aasks = [b['legs'][k] for k in add]
        if any(x is None for x in aasks): continue
        ra, rb = a['r'], b['r']
        theo = rb['posted'] / ra['posted']
        ma = ra['contracts'] / ra['stake']; mb = rb['contracts'] / rb['stake']
        real = mb / ma
        PAIRS.append(dict(kind='fill', session='fills:' + str(ra['slate_date']), base_n=len(A), ext_n=len(Bs), n_added=len(add),
                          added=sorted(t for t, s in add), added_asks=[round(x, 4) for x in aasks], inferred_ask=False,
                          base_posted=ra['posted'], ext_posted=rb['posted'], base_mult=ma, ext_mult=mb,
                          theo_lift=theo, real_lift=real, retention=real / theo,
                          relation=relation({t for t, s in A}, {t for t, s in add}), base_bucket=base_bucket(ra['posted']),
                          ask_band=ask_band(aasks), base_tags=[str(ra['tag'])], ext_tags=[str(rb['tag'])],
                          base_ff=ra['ff_allin'], ext_ff=rb['ff_allin']))

def pair_summary(ps, cluster=lambda p: p['session']):
    if not ps: return dict(n=0)
    ret = [p['retention'] for p in ps]
    return dict(n=len(ps), n_sessions=len({cluster(p) for p in ps}),
                median_retention=round(st.median(ret), 4), ci95_session=cluster_boot(ps, med('retention'), cluster),
                median_theo_lift=round(st.median([p['theo_lift'] for p in ps]), 4),
                median_real_lift=round(st.median([p['real_lift'] for p in ps]), 4),
                n_real_lift_below_1=sum(1 for p in ps if p['real_lift'] < 1 - 1e-9),
                n_real_lift_equal_1=sum(1 for p in ps if abs(p['real_lift'] - 1) <= 1e-9),
                share_retention_ge_1=round(sum(1 for p in ps if p['retention'] >= 1) / len(ps), 3))

# drop fill pairs that duplicate a quote pair (same base/ext posted and leg counts)
_qk = {(p['base_n'], p['ext_n'], round(p['base_posted'], 1), round(p['ext_posted'], 1)) for p in PAIRS if p['kind'] == 'quote'}
for p in PAIRS:
    p['dup_of_quote'] = p['kind'] == 'fill' and (p['base_n'], p['ext_n'], round(p['base_posted'], 1), round(p['ext_posted'], 1)) in _qk
PAIRS_U = [p for p in PAIRS if not p['dup_of_quote']]
safe_pairs = [p for p in PAIRS_U if p['ask_band'] == '92-99c']
q3 = dict(n_nested_pairs_all=len(PAIRS_U), n_fill_pairs_duplicating_quote_pairs=sum(1 for p in PAIRS if p['dup_of_quote']), n_quote_pairs=sum(1 for p in PAIRS if p['kind'] == 'quote'),
          n_fill_pairs=sum(1 for p in PAIRS if p['kind'] == 'fill'),
          definition='Pair = two quoted (or filled) combos in the same session/slate whose leg sets nest (base subset of extended), adding 1-4 legs. theo_lift = posted_ext / posted_base; real_lift = quoted_mult_ext / quoted_mult_base (pre-fee; fills: all-in mult ratio); retention = real_lift / theo_lift = marginal fill/fair of the added legs. real_lift < 1 means adding the legs lowered the realized multiplier.')
q3['safe_92_99_pairs'] = [dict({k: p[k] for k in ('kind', 'session', 'base_tags', 'ext_tags', 'base_n', 'ext_n', 'n_added', 'added', 'added_asks', 'inferred_ask', 'relation', 'base_bucket')},
                               base_posted=round(p['base_posted'], 2), theo_lift=round(p['theo_lift'], 4), real_lift=round(p['real_lift'], 4),
                               retention=round(p['retention'], 4), base_mult=round(p['base_mult'], 2), ext_mult=round(p['ext_mult'], 2),
                               base_ff=round(p['base_ff'], 4), ext_ff=round(p['ext_ff'], 4)) for p in safe_pairs]
q3['safe_92_99_summary'] = pair_summary(safe_pairs)
q3['safe_92_99_by_relation'] = {k: pair_summary([p for p in safe_pairs if p['relation'] == k]) for k in ['same_game', 'cross_game_same_sport', 'cross_sport', 'mixed']}
q3['safe_92_99_by_base_bucket'] = {k: pair_summary([p for p in safe_pairs if p['base_bucket'] == k]) for k in BB}
near = [p for p in PAIRS_U if p['ask_band'] in ('92-99c', '90-99c_incl_90-92')]
q3['near_safe_90_99_summary'] = pair_summary(near)
q3['near_safe_90_99_pairs'] = [dict(kind=p['kind'], session=p['session'], base=p['base_tags'], ext=p['ext_tags'], added_asks=p['added_asks'], relation=p['relation'],
                                   base_posted=round(p['base_posted'], 2), theo=round(p['theo_lift'], 4), real=round(p['real_lift'], 4), retention=round(p['retention'], 4)) for p in near]
q3['all_pairs_by_added_ask_band'] = {k: pair_summary([p for p in PAIRS if p['ask_band'] == k]) for k in ['92-99c', '90-99c_incl_90-92', '85-92c_mixed', '<85c_or_mixed']}
q3['all_pairs_by_relation'] = {k: pair_summary([p for p in PAIRS if p['relation'] == k]) for k in ['same_game', 'cross_game_same_sport', 'cross_sport', 'mixed']}
q3['all_pairs_by_base_bucket'] = {k: pair_summary([p for p in PAIRS if p['base_bucket'] == k]) for k in BB}
q3['relation_x_band'] = {}
for rel in ['same_game', 'cross_game_same_sport', 'cross_sport', 'mixed']:
    for band in ['92-99c', '90-99c_incl_90-92', '85-92c_mixed', '<85c_or_mixed']:
        ps = [p for p in PAIRS_U if p['relation'] == rel and p['ask_band'] == band]
        if ps: q3['relation_x_band'][f'{rel}|{band}'] = pair_summary(ps)
# single-leg additions only (cleanest marginal)
single = [p for p in PAIRS_U if p['n_added'] == 1]
q3['single_leg_additions_by_added_ask'] = {}
for lo, hi, lab in [(0, 0.85, '<85c'), (0.85, 0.90, '85-90c'), (0.90, 0.92, '90-92c'), (0.92, 0.9901, '92-99c')]:
    ps = [p for p in single if lo <= p['added_asks'][0] < hi]
    q3['single_leg_additions_by_added_ask'][lab] = pair_summary(ps)
q3['destroyed_examples'] = [dict(session=p['session'], base=p['base_tags'], ext=p['ext_tags'], added_asks=p['added_asks'], relation=p['relation'],
                                base_posted=round(p['base_posted'], 1), theo=round(p['theo_lift'], 3), real=round(p['real_lift'], 3),
                                base_mult=round(p['base_mult'], 1), ext_mult=round(p['ext_mult'], 1))
                           for p in sorted(PAIRS_U, key=lambda p: p['real_lift']) if p['real_lift'] < 1][:15]
res['q3_marginal_lift'] = q3

import pickle
pickle.dump(dict(res=res, F=F, QR=QR, PAIRS=PAIRS, shop=shop), open('/workspace/kms14/stage_mid.pkl', 'wb'))

# ------------------------------------------------------------------ Q4 settled 92-99c legs
def fee_pc(P):
    return math.ceil(round((P + 0.07 * P * (1 - P)) * 10000, 6)) / 10000 - P

def mtype(series, side):
    s = series or ''
    prot = 'PROT' in s
    base = s.replace('PROT', '')
    names = {
        'KXNBAPTS': 'NBA points', 'KXNBAREB': 'NBA rebounds', 'KXNBAAST': 'NBA assists', 'KXNBA3PT': 'NBA threes',
        'KXNBAPRA': 'NBA PRA', 'KXNBASTL': 'NBA steals', 'KXNBABLK': 'NBA blocks', 'KXNBASTOCK': 'NBA stocks',
        'KXNBA2D': 'NBA double-double', 'KXNBAGAME': 'NBA moneyline', 'KXNBASPREAD': 'NBA spread', 'KXNBATOTAL': 'NBA total',
        'KXNBATEAMTOTAL': 'NBA team total', 'KXNBA1HTOTAL': 'NBA 1H total', 'KXNBA1HSPREAD': 'NBA 1H spread',
        'KXNHLPTS': 'NHL points', 'KXNHLAST': 'NHL assists', 'KXNHLGOAL': 'NHL goals', 'KXNHLGAME': 'NHL moneyline',
        'KXNHLSPREAD': 'NHL spread', 'KXNHLTOTAL': 'NHL total',
        'KXNFLRECYDS': 'NFL rec yds', 'KXNFLRSHYDS': 'NFL rush yds', 'KXNFLPASSYDS': 'NFL pass yds', 'KXNFLTD': 'NFL TD',
        'KXNFLREC': 'NFL receptions', 'KXNFLGAME': 'NFL moneyline', 'KXNFLSPREAD': 'NFL spread', 'KXNFLTOTAL': 'NFL total',
        'KXNFLTEAMTOTAL': 'NFL team total',
        'KXNCAAMBSPREAD': 'NCAAB spread', 'KXNCAAMBTOTAL': 'NCAAB total', 'KXNCAAMBGAME': 'NCAAB moneyline',
    }
    nm = names.get(base, base)
    return f"{nm} {'YES' if side == 'yes' else 'NO'}{' PROT' if prot else ''}"

def jeffreys_ci(k, n):
    # Wilson-free simple normal approx not used; use Jeffreys via beta quantiles approximation by bisection on regularized incomplete beta is heavy.
    # Use Clopper-Pearson via beta inverse approximation: use Wilson score.
    if n == 0: return None
    z = 1.959964
    ph = k / n
    den = 1 + z * z / n
    c = (ph + z * z / (2 * n)) / den
    h = z * math.sqrt(ph * (1 - ph) / n + z * z / (4 * n * n)) / den
    return [round(max(0, c - h), 4), round(min(1, c + h), 4)]

def leg_group_stats(rows, cluster_key='game'):
    n = len(rows)
    if n == 0: return dict(n=0)
    hits = sum(r['hit'] for r in rows)
    hit = hits / n
    ask = st.mean([r['ask'] for r in rows])
    bust = 1 - hit
    games = len({r[cluster_key] for r in rows})
    ev = st.mean([r['hit'] / r['ask'] - 1 for r in rows])
    ev_fee = st.mean([r['hit'] / (r['ask'] + fee_pc(r['ask'])) - 1 for r in rows])
    def boot(stat):
        return cluster_boot(rows, stat, lambda r: r[cluster_key], B=1000)
    hit_ci = boot(lambda s: sum(x['hit'] for x in s) / len(s))
    diff_ci = boot(lambda s: sum(x['hit'] for x in s) / len(s) - st.mean([x['ask'] for x in s]))
    evf_ci = boot(lambda s: st.mean([x['hit'] / (x['ask'] + fee_pc(x['ask'])) - 1 for x in s]))
    lmpb = (math.log(1 / ask) / bust) if bust > 0 else None
    return dict(n=n, games=games, hits=hits, misses=n - hits, mean_ask=round(ask, 4), theo_lift=round(1 / ask, 4),
                hit_rate=round(hit, 4), hit_ci95_game=hit_ci, hit_wilson95=jeffreys_ci(hits, n),
                bust_rate=round(bust, 4), hit_minus_ask=round(hit - ask, 4), hit_minus_ask_ci95_game=diff_ci,
                log_mult_per_bust=round(lmpb, 3) if lmpb is not None else 'inf (0 misses)',
                ev_per_leg=round(ev, 4), ev_per_leg_after_fee=round(ev_fee, 4), ev_after_fee_ci95_game=evf_ci)

# forward tracker: last pre-tip snapshot per (ticker, side)
ft_res = {}
for l in open(f'{ROOT}/research/forward_tracker/results.jsonl'):
    o = json.loads(l); ft_res[o['ticker']] = o
ft_last = {}
for l in open(f'{ROOT}/research/forward_tracker/log.jsonl'):
    o = json.loads(l)
    if not o.get('logged_at') or not o.get('tip') or o['logged_at'] >= o['tip']: continue
    k = (o['ticker'], o['side'])
    prev = ft_last.get(k)
    if prev is None or o['logged_at'] > prev['logged_at']:
        ft_last[k] = o
FT = []
ft_status = collections.Counter()
for (t, side), o in ft_last.items():
    a = fnum(o.get('ask'))
    if a is None or not (0.92 <= a <= 0.99): continue
    rr = ft_res.get(t)
    if not rr: ft_status['no_result'] += 1; continue
    if rr.get('status') == 'void' or rr.get('result') not in ('yes', 'no'):
        ft_status['void_or_other'] += 1; continue
    ft_status['graded'] += 1
    FT.append(dict(ticker=t, side=side, ask=a, hit=1 if rr['result'] == side else 0, sport=o.get('sport'),
                   series=series_of(t), game=o.get('game_id') or o.get('event'), tip=o.get('tip'),
                   type=mtype(series_of(t), side), model_p=o.get('model_p'), cal_p=o.get('cal_p')))

# placed legs: leg_grades rows in combos log, unique (ticker, side)
placed = {}
for o in combos:
    if o.get('row_type') != 'leg_grades': continue
    for g in o.get('legs') or []:
        if g.get('outcome') not in ('hit', 'miss'): continue
        a = fnum(g.get('side_ask'))
        if a is None or not (0.92 <= a <= 0.99): continue
        t = g.get('market_ticker'); side = (g.get('side') or '').lower()
        placed[(t, side)] = dict(ticker=t, side=side, ask=a, hit=1 if g['outcome'] == 'hit' else 0,
                                 sport=g.get('sport_from_series') or sport_of_series(series_of(t)), series=g.get('series') or series_of(t),
                                 game=gkey(t), type=mtype(g.get('series') or series_of(t), side))
PL = list(placed.values())
# execution-audit leg grade files (Dec 16-25) as a cross-check / supplement
aud_legs = {}
for f in sorted(glob.glob(f'{ROOT}/research/execution_audit/*_leg_grades.json')):
    if '--help' in f: continue
    o = json.load(open(f))
    for g in o.get('legs_detail', []):
        if g.get('hit') is None: continue
        a = fnum(g.get('ask'))
        if a is None or not (0.92 <= a <= 0.99): continue
        t = g.get('ticker'); side = (g.get('side') or '').lower()
        aud_legs[(t, side)] = dict(ticker=t, side=side, ask=a, hit=1 if g.get('hit') else 0, game=gkey(t),
                                   sport=(g.get('sport') or '').lower(), series=series_of(t), type=mtype(series_of(t), side), live=g.get('live'))
AL = list(aud_legs.values())

def by_type(rows, min_n=1):
    out = {}
    groups = collections.defaultdict(list)
    for r in rows: groups[r['type']].append(r)
    for k, v in groups.items():
        if len(v) >= min_n: out[k] = leg_group_stats(v)
    return dict(sorted(out.items(), key=lambda kv: -(kv[1].get('ev_per_leg_after_fee') or -9)))

q4 = dict(definitions='92-99c leg = 0.92 <= side ask <= 0.99. hit = settled result equals the leg side. bust_rate = 1 - hit_rate. theo lift = 1/mean ask. log_mult_per_bust = ln(1/mean ask)/bust_rate: above ln(1/mean ask) x ... see note. ev_per_leg = mean(hit/ask - 1); after fee uses ask + ceil-centicent taker fee. CIs: game-clustered bootstrap (1000) plus Wilson 95% on legs.',
          forward_tracker=dict(status=dict(ft_status), overall=leg_group_stats(FT), by_type=by_type(FT),
                               by_sport_side={f'{s}|{sd}': leg_group_stats([r for r in FT if r['sport'] == s and r['side'] == sd])
                                              for s, sd in sorted({(r['sport'], r['side']) for r in FT})},
                               by_ask_band={b: leg_group_stats([r for r in FT if lo <= r['ask'] < hi]) for b, lo, hi in [('0.92-0.95', 0.92, 0.95), ('0.95-0.97', 0.95, 0.97), ('0.97-0.99', 0.97, 0.9901)]}),
          placed_legs=dict(overall=leg_group_stats(PL), by_type=by_type(PL),
                           by_sport_side={f'{s}|{sd}': leg_group_stats([r for r in PL if r['sport'] == s and r['side'] == sd])
                                          for s, sd in sorted({(r['sport'], r['side']) for r in PL})},
                           prot_vs_reg={k: leg_group_stats([r for r in PL if (('PROT' in r['series']) == (k == 'PROT'))]) for k in ['PROT', 'REG']},
                           by_side={sd: leg_group_stats([r for r in PL if r['side'] == sd]) for sd in ['yes', 'no']},
                           by_ask_band={b: leg_group_stats([r for r in PL if lo <= r['ask'] < hi]) for b, lo, hi in [('0.92-0.95', 0.92, 0.95), ('0.95-0.97', 0.95, 0.97), ('0.97-0.99', 0.97, 0.9901)]}),
          audit_leg_grades_crosscheck=dict(overall=leg_group_stats(AL), by_type=by_type(AL),
                                          overlap_with_placed=len(set(aud_legs) & set(placed))))
res['q4_safe_leg_settlement'] = q4

# typical maker retention used for "after maker retention"
ret_by_pb = {b: q1['by_posted_bucket'][b]['allin']['median'] for b in PB_ORDER}
res['typical_allin_fill_fair_by_posted_bucket'] = ret_by_pb

def clean(o):
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items() if k != 'row'}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, float):
        if math.isnan(o) or math.isinf(o): return None
        return round(o, 6)
    return o

res['fills_detail'] = [{k: v for k, v in r.items() if k not in ('row', 'sports')} | {'sports': r['sports']} for r in F]
res['pairs_detail'] = PAIRS
json.dump(clean(res), open(OUT, 'w'), indent=1, default=str)
print('wrote', OUT, 'fills', len(F), 'pairs', len(PAIRS), 'FT', len(FT), 'placed', len(PL), 'audit legs', len(AL))
