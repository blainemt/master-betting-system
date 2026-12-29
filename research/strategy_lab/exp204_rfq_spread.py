"""Exp 204 (IDEA-262): spread pass-through in logged Dec 1-4 RFQ quotes. Spec exp204_SPEC_exploratory.md. Paper only, read-only."""
import json, datetime, bisect, collections
from pathlib import Path
import numpy as np
ROOT = Path('/workspace/master-betting'); OUT = Path(__file__).resolve().parent; B = 2000; SEED = 20261208
ts = datetime.datetime.fromisoformat
def jl(p): return [json.loads(l) for l in open(p) if l.strip()]
Q = []
for r in jl(ROOT / 'data/real_kalshi_combos.jsonl'):
    if r.get('event') != 'accept_fill': continue
    t = r.get('ts_rfq') or r.get('ts_pt'); d = ts(t).date().isoformat()
    if '2026-12-01' <= d <= '2026-12-04': Q.append(dict(r, _t=ts(t), _d=d))
tr = collections.defaultdict(list)
with open(ROOT / 'research/forward_tracker/log.jsonl') as fh:
    for l in fh:
        r = json.loads(l)
        if ts(r['logged_at']) < ts(r['tip']) and r.get('bid') is not None and r.get('ask') is not None: tr[r['leg']].append((ts(r['logged_at']), r['ask'], r['bid']))
for k in tr: tr[k].sort(key=lambda x: x[0])
def nearest(leg, t):
    L = tr.get(leg)
    if not L: return None
    ks = [x[0] for x in L]; i = bisect.bisect_left(ks, t); c = [j for j in (i - 1, i) if 0 <= j < len(L)]
    j = min(c, key=lambda j: (abs((L[j][0] - t).total_seconds()), L[j][0])); return L[j]
def design(q, maxdt, same_time=False, ask_tol=None):
    x1 = x2 = 0.0; dts = []; dask = []; before = 0
    for l in q['legs']:
        leg = f"{l['ticker']}:{l['side']}"; m = nearest(leg, q['_t'])
        if m is None: return None
        dt = (m[0] - q['_t']).total_seconds() / 60
        if abs(dt) > maxdt: return None
        a = m[1] if same_time else l.get('live_ask'); b = m[2]
        if a is None or not (b > 0 and a > 0 and b <= a): return None
        da = abs(m[1] - l['live_ask']) if l.get('live_ask') is not None else np.nan
        if ask_tol is not None and not (da <= ask_tol): return None
        mid = (a + b) / 2; x1 -= np.log(mid); x2 += np.log(a / mid); dts.append(dt); dask.append(da); before += dt <= 0
    return dict(x1=x1, x2=x2, maxdt=float(max(abs(d) for d in dts)), med_dask=float(np.nanmedian(dask)), n_before=before, n_legs=len(dts))
def ols(X, y):
    A = np.column_stack([np.ones(len(y)), X]); b, *_ = np.linalg.lstsq(A, y, rcond=None); return b
def fit(rows, ycol, rng):
    y = np.log([r[ycol] for r in rows]); X = np.array([[r['x1'], r['x2']] for r in rows]); b = ols(X, y); n = len(y)
    bs = []
    for _ in range(B):
        i = rng.integers(0, n, n)
        if np.linalg.matrix_rank(np.column_stack([np.ones(n), X[i]])) < 3: continue
        bs.append(ols(X[i], y[i]))
    bs = np.array(bs); beta = -b[2]; bb = -bs[:, 2]
    o = dict(n_quotes=n, b1_mid_term=round(float(b[1]), 3), b1_CI95=[round(float(np.percentile(bs[:, 1], 2.5)), 3), round(float(np.percentile(bs[:, 1], 97.5)), 3)], beta_spread=round(float(beta), 3), beta_CI95=[round(float(np.percentile(bb, 2.5)), 3), round(float(np.percentile(bb, 97.5)), 3)], intercept=round(float(b[0]), 3), r2=round(float(1 - ((y - np.column_stack([np.ones(n), X]) @ b) ** 2).sum() / ((y - y.mean()) ** 2).sum()), 3), sd_x2=round(float(X[:, 1].std()), 3), boot_ok=len(bs))
    nights = collections.Counter(r['_d'] for r in rows); o['nights_usable_ge5'] = sorted(d for d, c in nights.items() if c >= 5); o['quotes_by_night'] = dict(sorted(nights.items()))
    loo = {}
    for d in o['quotes_by_night']:
        s = [r for r in rows if r['_d'] != d]
        if len(s) >= 8: loo[d] = round(float(-ols(np.array([[r['x1'], r['x2']] for r in s]), np.log([r[ycol] for r in s]))[2]), 3)
    o['leave_one_night_out_beta'] = loo
    games = {l['game'] for r in rows for l in r['legs'] if l.get('game')}; ds = sorted(nights)
    o['IDEA56'] = dict(n_quotes=n, n_games=len(games), n_nights=len(o['nights_usable_ge5']), n_days=len(ds), date_min=ds[0], date_max=ds[-1])
    w = o['beta_CI95'][1] - o['beta_CI95'][0]
    o['flags'] = 'TOO SHORT (n_days<14)' + ('; TOO FEW QUOTES (<150)' if n < 150 else '') + ('; TOO THIN (CI width>0.5)' if w > 0.5 else '')
    o['bar_beta_lt1_CIup_lt1_n150_nights3'] = bool(beta < 1 and o['beta_CI95'][1] < 1 and n >= 150 and len(o['nights_usable_ge5']) >= 3)
    return o
res = dict(spec='exp204_SPEC_exploratory.md', run_at=datetime.datetime.now().isoformat(timespec='seconds'), B=B, seed=SEED, accept_fill_dec1_4=len(Q), by_date=dict(sorted(collections.Counter(q['_d'] for q in Q).items())))
res['identity_check_posted_vs_1_over_ask_joint_max_abs_rel_err'] = float(max(abs(float(q['posted_mult']) * float(q['ask_joint']) - 1) for q in Q))
for q in Q:
    q['P'] = float(q['posted_mult']); q['Qm'] = 1 / (1 - float(q['chosen_quote']['no_bid_dollars']))
res['Q_multiple_vs_posted_ratio_median'] = float(np.median([q['Qm'] / q['P'] for q in Q]))
variants = {'PRIMARY_90min': dict(maxdt=90), 'S1_45min': dict(maxdt=45), 'S2_180min': dict(maxdt=180), 'S3_tracker_ask_and_bid': dict(maxdt=90, same_time=True), 'S4_ask_tol_0.05': dict(maxdt=90, ask_tol=0.05)}
res['coverage'] = {}; res['regressions'] = {}
for nm, kw in variants.items():
    use = []
    for q in Q:
        d = design(q, **kw)
        if d: use.append(dict(q, **d))
    cov = dict(usable=len(use), by_date=dict(sorted(collections.Counter(q['_d'] for q in use).items())))
    if use:
        cov['stale'] = dict(share_maxdt_gt_60min=round(float(np.mean([q['maxdt'] > 60 for q in use])), 3), median_maxdt_min=round(float(np.median([q['maxdt'] for q in use])), 1), median_of_median_abs_dask=round(float(np.median([q['med_dask'] for q in use])), 4), share_legs_matched_row_at_or_before_quote=round(float(sum(q['n_before'] for q in use) / sum(q['n_legs'] for q in use)), 3))
    res['coverage'][nm] = cov
    if len(use) >= 8:
        res['regressions'][nm] = {y: fit(use, ycol, np.random.default_rng(SEED)) for y, ycol in (('P_posted', 'P'), ('Q_maker_quote', 'Qm'))}
# reasons for exclusion in the primary (all legs matched?)
nm_ = collections.Counter()
for q in Q:
    missing = sum(1 for l in q['legs'] if nearest(f"{l['ticker']}:{l['side']}", q['_t']) is None)
    nm_[(q['_d'], 'all_legs_in_tracker' if missing == 0 else ('some' if missing < len(q['legs']) else 'none'))] += 1
res['tracker_leg_presence_by_date'] = {f'{k[0]}|{k[1]}': v for k, v in sorted(nm_.items())}
json.dump(res, open(OUT / 'exp204_rfq_spread_results.json', 'w'), indent=1)
print(json.dumps(res, indent=1)[:9000])
