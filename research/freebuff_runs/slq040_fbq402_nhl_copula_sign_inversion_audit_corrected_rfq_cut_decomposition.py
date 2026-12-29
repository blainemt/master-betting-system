#!/usr/bin/env python3
"""SLQ-040: audit of FBQ-402 NHL low-total Points-NO/SOG-NO copula EDGE (sign-inversion corrected RFQ cut, correlation-pricing stress, ticket decomposition, break-even frontier, F3 real-ask coverage)."""
from __future__ import annotations
import importlib.util, itertools, json, math, time
from datetime import datetime
from zoneinfo import ZoneInfo
from scipy.stats import norm
from pathlib import Path
import numpy as np
import pyarrow.parquet as pq
import pandas as pd

T0 = time.time()
def log(msg):
    print(f"[{time.time()-T0:7.1f}s] {msg}", flush=True)

ROOT = Path('/workspace/master-betting')
HERE = ROOT / 'research' / 'freebuff_runs'

_spec = importlib.util.spec_from_file_location(
    'fbq390_engine', HERE / 'fbq390_copula_tail_dependence_buckets_vs_kalshi_rfq_pricing.py')
fbq390 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(fbq390)

SEED = 4022026
NOV_EXCL = {'2026-11-28', '2026-11-29'}
FOLD_DEFS = [('F1', {'2023-24'}, {'2024-25'}), ('F2', {'2023-24', '2024-25'}, {'2025-26'})]
MODELS = ['independence', 'gaussian', 'clayton', 'gumbel']
CUTS = [1.00, 1.04, 1.0854, 1.15, 1.25]
STRATA = ['low', 'mid', 'high']
FAMILIES = ['B', 'C', 'D']

def ece_score(p, y, nbins=10):
    edges = np.linspace(0.0, 1.0, nbins + 1)
    idx = np.clip(np.searchsorted(edges[1:-1], p, side='right'), 0, nbins - 1)
    e = 0.0
    n = len(p)
    for b in range(nbins):
        m = idx == b
        if m.any():
            e += m.sum() / max(n, 1) * abs(float(np.mean(p[m])) - float(np.mean(y[m])))
    return float(e)

def strat_of(t):
    if t is None: return 'na'
    if t <= 2.35: return 'low'
    if t <= 2.85: return 'mid'
    return 'high'

def taker_fee(p):
    x = 0.07 * p * (1.0 - p) * 100.0
    r = round(x)
    if abs(x - r) < 1e-9:
        return r / 100.0
    return math.ceil(x) / 100.0

def maker_fee(p):
    x = 0.0175 * p * (1.0 - p) * 100.0
    r = round(x)
    if abs(x - r) < 1e-9:
        return r / 100.0
    return math.ceil(x) / 100.0

def arr_2d(series):
    return np.array([np.asarray(v, dtype=float) for v in series.tolist()], dtype=float)

def arr_2d_int(series):
    return np.array([np.asarray(v, dtype=int) for v in series.tolist()], dtype=int)

def roi_from_prices(y, p, price, rate):
    fee = np.array([ (taker_fee if rate==0.07 else maker_fee)(x) for x in price ])
    cost = price + fee
    sel = p > cost
    if not np.any(sel):
        return None
    profit = float(np.sum((y - cost)[sel]))
    csum = float(np.sum(cost[sel]))
    if csum <= 0:
        return None
    return profit / csum

# ---------------- load data
FS = HERE / 'fs_nhl_dataset.parquet'
COLS = ['gid','pid','team','opp','date','season','y_goals','y_points','y_sog','close_tot',
        'b2b','backup','goalie_b2b','opp_b2b','opp_backup','opp_goalie_b2b',
        'opp_team_ga10','opp_team_sog_a10']
df = pq.read_table(FS, columns=COLS).to_pandas()
df = df[~df['date'].isin(NOV_EXCL)].copy()
log(f"fs rows: {len(df)}")
df['yP'] = (df['y_points'] < 1).astype(int)
df['yS'] = (df['y_sog'] < 2).astype(int)
uP = df.groupby('pid')['yP'].mean()
uS = df.groupby('pid')['yS'].mean()
df['uP'] = df['pid'].map(uP)
df['uS'] = df['pid'].map(uS)

tt = df.groupby(['gid','team'])['y_goals'].sum().rename('team_tot').reset_index()
df = df.merge(tt, on=['gid','team'], how='left')

def strat_of2(t):
    return strat_of(t)
df['stratum'] = df['team_tot'].map(strat_of2)

# ---------------- build pairs (copy of FBQ-402)
MAXP = 5
recs = []
def add_pair(gid, date, season, team, family, u_list, y_list):
    recs.append(dict(gid=gid, date=date, season=season, team=team, family=family,
                     u=np.array(u_list, dtype=float), y=np.array(y_list, dtype=int),
                     y_joint=int(np.prod(y_list)) if len(y_list) else 0,
                     stratum='na'))
for (gid, team), g in df.groupby(['gid','team'], sort=False):
    pids = sorted(g['pid'].unique())[:MAXP]
    info = g.groupby('pid', sort=False).first().to_dict('index')
    for i, j in itertools.combinations(pids, 2):
        a, b = info[i], info[j]
        add_pair(gid, a['date'], a['season'], team, 'B', [a['uP'], b['uP']], [a['yP'], b['yP']])
        for (x, y_) in ((i, j), (j, i)):
            add_pair(gid, info[x]['date'], info[x]['season'], team, 'C',
                     [info[x]['uP'], info[y_]['uS']], [info[x]['yP'], info[y_]['yS']])
        for c in pids:
            if c in (i, j): continue
            cc = info[c]
            add_pair(gid, cc['date'], cc['season'], team, 'D',
                     [a['uP'], b['uP'], cc['uS']], [a['yP'], b['yP'], cc['yS']])

P = pd.DataFrame(recs)
P['k'] = P['family'].map({'B': 2, 'C': 2, 'D': 3})
log(f"pairs built: {len(P)}")

def liq_ok(row):
    u = np.asarray(row['u'], dtype=float)
    if len(u) < 2: return True
    return bool(np.max(np.abs(u[:, None] - u[None, :])) <= 0.05)
P['liq'] = P.apply(liq_ok, axis=1)
P = P[P['liq']].copy()
log(f"pairs after liquidity filter: {len(P)}")

tt2 = df.groupby(['gid','team'])['y_goals'].sum().rename('team_tot').reset_index()
P = P.merge(tt2, on=['gid','team'], how='left')
P['stratum'] = P['team_tot'].map(strat_of2)
P = P.drop(columns=['team_tot'], errors='ignore')
log(f"P rows: {len(P)}")

# cells
cells = []
for name, tr, te in FOLD_DEFS:
    for family in FAMILIES:
        for s in STRATA:
            sub = P[P['stratum'] == s]
            trn = sub[(sub['season'].isin(tr)) & (sub['family'] == family)]
            tst = sub[(sub['season'].isin(te)) & (sub['family'] == family)]
            cells.append(dict(fold=name, family=family, stratum=s, train=trn, test=tst))
log(f"cells: {len(cells)}")

# fits
def fit_cell(train, k, seed=SEED):
    u = arr_2d(train['u'])
    y = arr_2d_int(train['y'])
    if k == 2:
        fb = fbq390.fit_bivariate(u[:, 0], u[:, 1], y[:, 0], y[:, 1], seed=seed)
    else:
        fb = fbq390.fit_triple_composite(u[:, 0], u[:, 1], u[:, 2],
                                          y[:, 0], y[:, 1], y[:, 2], seed=seed)
    fits = {'independence': None}
    for m in ['gaussian', 'clayton', 'gumbel']:
        fits[m] = fb['fits'][m]['param']
    return fits

def pred_model(model, params, u_row, k):
    u_row = np.asarray(u_row, dtype=float)
    if model == 'independence':
        v = float(np.prod(u_row))
    elif k == 2:
        v = fbq390.pair_predict(u_row[0], u_row[1], model, params)
    else:
        v = fbq390.triple_predict(u_row[0], u_row[1], u_row[2], model, params)
    v = np.asarray(v, dtype=float).reshape(-1)
    return float(v[0])

def row_metrics(y, p):
    brier = float(np.mean((y - p) ** 2))
    ll = float(-np.mean(y * np.log(np.clip(p, 1e-12, 1 - 1e-12))
                         + (1 - y) * np.log(np.clip(1 - p, 1e-12, 1 - 1e-12))))
    ece = ece_score(p, y)
    return brier, ll, ece

results = []
skipped = []
for c in cells:
    train, test = c['train'], c['test']
    if len(train) < 30 or len(test) < 10:
        skipped.append((c['fold'], c['family'], c['stratum'], len(train), len(test)))
        continue
    k = int(test['k'].iloc[0])
    params = fit_cell(train, k)
    cell_res = {}
    rowdata = {}
    for model in MODELS:
        u_t = arr_2d(test['u'])
        y_t = test['y_joint'].to_numpy(dtype=int)
        p_arr = np.array([pred_model(model, params[model], u_t[i], k) for i in range(len(test))])
        brier, ll, ece = row_metrics(y_t, p_arr)
        roi = {}
        for cut in CUTS:
            q = np.prod(u_t, axis=1)
            q = np.clip(q, 1e-6, 1.0 - 1e-6)
            price_bug = np.clip(q / cut, 1e-6, 1.0 - 1e-6)
            roi[('buggy', cut)] = roi_from_prices(y_t, p_arr, price_bug, 0.07)
            price_corr = np.clip(q * cut, 0.01, 0.99)
            roi[('corrected', cut)] = roi_from_prices(y_t, p_arr, price_corr, 0.07)
        cell_res[model] = dict(n_test=len(test), brier=brier, logloss=ll, ece=ece, roi=roi)
        rowdata[model] = dict(u=[list(map(float, r)) for r in u_t],
                               y=[int(v) for v in y_t],
                               gid=[str(v) for v in test['gid'].tolist()],
                               date=[str(v) for v in test['date'].tolist()],
                               p=[float(v) for v in p_arr])
    results.append(dict(fold=c['fold'], family=c['family'], stratum=c['stratum'], k=k,
                        n_train=len(train), n_test=len(test), models=cell_res, params=params,
                        rowdata=rowdata))
log(f"cells evaluated: {len(results)}; skipped: {len(skipped)}")
for s in skipped:
    log(f"  skipped {s}")
for r in results:
    log(f"  {r['fold']} {r['family']} {r['stratum']} n_test={r['n_test']} " +
        " | ".join(f"{m}: brier={r['models'][m]['brier']:.4f} ll={r['models'][m]['logloss']:.4f}" for m in MODELS))


def boot_mean_ci(dvec, cluster, B=1000, seed=4022026):
    n=len(dvec)
    uniq, inv = np.unique(cluster, return_inverse=True)
    C=len(uniq)
    counts=np.bincount(inv, minlength=C).astype(float)
    p=counts/n
    rng=np.random.default_rng(seed)
    members=[np.where(inv==c)[0] for c in range(C)]
    stats=np.empty(B)
    for b in range(B):
        cnt=rng.multinomial(n, p)
        idx=np.empty(n,dtype=int)
        pos=0
        for c in range(C):
            m=int(cnt[c])
            if m>0:
                mem=members[c]
                idx[pos:pos+m]=mem[rng.integers(0, len(mem), m)]
                pos+=m
        stats[b]=dvec[idx].mean()
    lo,hi=float(np.quantile(stats,0.025)), float(np.quantile(stats,0.975))
    return lo,hi

tests=[]
for r in results:
    rd=r['rowdata']['independence']
    y=np.array(rd['y']); gid=np.array(rd['gid']); date=np.array(rd['date'])
    for metric in ['brier','logloss']:
        p_ind=np.array(rd['p'])
        if metric=='brier':
            def rowval(y,p):
                return (y-p)**2
        else:
            def rowval(y,p):
                p=np.clip(p,1e-12,1-1e-12)
                return -(y*np.log(p)+(1-y)*np.log(1-p))
        base_row=rowval(y,p_ind)
        for model in ['gaussian','clayton','gumbel']:
            p_mod=np.array(r['rowdata'][model]['p'])
            dvec=base_row-rowval(y,p_mod)
            delta=float(dvec.mean())
            lo_g,hi_g=boot_mean_ci(dvec,gid)
            lo_d,hi_d=boot_mean_ci(dvec,date)
            seg=max((hi_g-lo_g),(hi_d-lo_d))
            se=seg/3.290964
            z=delta/se if se>0 else 0.0
            pval=float(2*norm.sf(abs(z)))
            tests.append(dict(fold=r['fold'],family=r['family'],stratum=r['stratum'],
                               metric=metric,model=model,delta=delta,
                               ci_gid=[lo_g,hi_g],ci_date=[lo_d,hi_d],
                               se=se,p=pval))

# BH/Holm via fbq390
import importlib.util
spec=importlib.util.spec_from_file_location('fbq390','/workspace/master-betting/research/freebuff_runs/fbq390_copula_tail_dependence_buckets_vs_kalshi_rfq_pricing.py')
fbq390=importlib.util.module_from_spec(spec); spec.loader.exec_module(fbq390)
ps=np.array([t['p'] for t in tests])
bh=fbq390.bh_adjust(ps)
holm=fbq390.holm_adjust(ps)
for i,t in enumerate(tests):
    t['bh_q']=float(bh[i]); t['holm_p']=float(holm[i])
    t['imp_pass']=(t['delta']>0 and t['ci_gid'][0]>0 and t['ci_date'][0]>0 and t['bh_q']<=0.05)


# ---------------------------------------------------------------- stage C
CUT_GRID = [1.00, 1.04, 1.0854, 1.15, 1.25]
ALPHA_GRID = [0.0, 0.25, 0.50, 0.75, 1.0]
MODELS_ALL = ['independence', 'gaussian', 'clayton', 'gumbel']

def load_empirical_cut_lookup():
    jpath = HERE / 'slq028_h29_empirical_posted_mult_no_share_rfq_cut_sub25x_decomposition.json'
    j = json.load(open(jpath))
    table = {}
    for key in ['H_M1', 'H_M1_emp', 'H_M2_full']:
        h = j['h29_surface'].get(key)
        if not h:
            continue
        for row in h['surface']:
            table[(int(row['M']), float(row.get('gamma_no', h.get('gamma_no', 1.0))))] = float(row['cut'])
    return table

EMP_CUT_TABLE = load_empirical_cut_lookup()

def empirical_cut_for(k, no_share=1.0):
    if (k, no_share) in EMP_CUT_TABLE:
        return EMP_CUT_TABLE[(k, no_share)]
    return 1.0854387746785377

def roi_at_cut_alpha0(r, model, cut):
    rd = r['rowdata'][model]
    u = np.array(rd['u']); y = np.array(rd['y']); p = np.array(rd['p'])
    q = np.prod(u, axis=1)
    price = np.clip(q * cut, 0.01, 0.99)
    return roi_from_prices(y, p, price, 0.07)

def roi_at_cut_alpha(r, model, cut, alpha):
    rd = r['rowdata'][model]
    u = np.array(rd['u']); y = np.array(rd['y']); p = np.array(rd['p'])
    q = np.prod(u, axis=1)
    qb = (1.0 - alpha) * q + alpha * p
    price = np.clip(qb * cut, 0.01, 0.99)
    return roi_from_prices(y, p, price, 0.07)

def feas_of_price(price):
    fees = np.array([taker_fee(x) for x in price])
    return float(np.mean((price + fees) <= 0.99))

cutgrid = {}
feas_by_cfg = {}
for r in results:
    for model in MODELS_ALL:
        rd = r['rowdata'][model]
        u = np.array(rd['u']); y = np.array(rd['y']); p = np.array(rd['p'])
        q = np.prod(u, axis=1)
        for cut in CUT_GRID:
            for alpha in ALPHA_GRID:
                qb = (1.0 - alpha) * q + alpha * p
                price = np.clip(qb * cut, 0.01, 0.99)
                roi = roi_from_prices(y, p, price, 0.07)
                feas = feas_of_price(price)
                cutgrid[(r['fold'], r['family'], r['stratum'], model, cut, alpha)] = dict(roi=roi, feas=feas)
                key = (cut, alpha)
                feas_by_cfg.setdefault(key, []).append(feas)
feas_by_cfg = {k: float(np.mean(v)) for k, v in feas_by_cfg.items()}

break_even = {}
for key in [('F1', 'B', 'low'), ('F2', 'B', 'low'), ('F1', 'D', 'low'), ('F2', 'D', 'low')]:
    r = [x for x in results if (x['fold'], x['family'], x['stratum']) == key][0]
    bestm = min([m for m in MODELS_ALL if m != 'independence'],
                 key=lambda m: r['models'][m]['brier'])
    cut_star = None
    for cut in np.arange(1.0, 3.0001, 0.001):
        roi = roi_at_cut_alpha0(r, bestm, float(cut))
        if roi is None or roi <= 0:
            cut_star = float(cut)
            break
    alpha_star = None
    for alpha in np.arange(0.0, 1.0001, 0.005):
        roi = roi_at_cut_alpha(r, bestm, 1.0854, float(alpha))
        if roi is None or roi <= 0:
            alpha_star = float(alpha)
            break
    break_even[key] = dict(model=bestm, cut_star=cut_star, alpha_star=alpha_star)

# ticket decomposition
tickets = {}
for r in results:
    cut0 = empirical_cut_for(int(r['k']), 1.0)
    rd = r['rowdata']['independence']
    u = np.array(rd['u']); y = np.array(rd['y']); p = np.array(rd['p'])
    q = np.prod(u, axis=1)
    price0 = np.clip(q * cut0, 0.01, 0.99)
    t0 = roi_from_prices(y, p, price0, 0.07)
    price1 = np.clip(q * 1.00, 0.01, 0.99)
    t1 = roi_from_prices(y, p, price1, 0.07)
    t2 = None
    if r['stratum'] == 'low':
        med = rd['date'][len(rd['date'])//2]
        m1 = np.array([d < med for d in rd['date']])
        def stage_roi(mask):
            if not np.any(mask):
                return None
            qs = np.prod(u[mask], axis=1)
            q_stage = float(np.prod(qs))
            y_stage = int(np.prod(y[mask]))
            price = np.array([q_stage])
            return roi_from_prices(np.array([y_stage]), np.array([q_stage]), price, 0.07)
        t2 = dict(stage1=stage_roi(m1), stage2=stage_roi(~m1))
    tickets[(r['fold'], r['family'], r['stratum'])] = dict(T0=t0, T1=t1, T2=t2)


# ---------------------------------------------------------------- stage D
# F3 Dec-2026 real Kalshi quote coverage (ET dates) + shadow_quotes.db status
import glob as _glob
f3_files = sorted(_glob.glob(str(ROOT / 'research' / 'model_continuous' / 'quote_time_log' / 'log' / '*.parquet')))
f3_rows = 0
f3_dates = set()
for f in f3_files:
    t = pq.read_table(f, columns=['game_date_pt'])
    f3_rows += t.num_rows
    col = t.column('game_date_pt').to_pylist()
    f3_dates.update([d for d in col if d])
f3_results_path = ROOT / 'research' / 'forward_tracker' / 'results.jsonl'
n_res = 0
res_dates = set()
with open(f3_results_path) as f:
    for line in f:
        line = line.strip()
        if not line:
            continue
        n_res += 1
        try:
            obj = json.loads(line)
            # settled timestamp -> ET date (UTC-8)
            ts = obj.get('settled') or obj.get('fetched_at')
            if ts:
                dt = datetime.fromisoformat(ts.replace('Z', '+00:00'))
                dt = dt.astimezone(ZoneInfo('America/New_York'))
                res_dates.add(dt.date().isoformat())
        except Exception:
            pass
f3_coverage = dict(n_quote_rows=f3_rows, n_result_rows=n_res,
                    n_quote_dates=len(f3_dates), quote_date_min=min(f3_dates) if f3_dates else None,
                    quote_date_max=max(f3_dates) if f3_dates else None,
                    n_result_dates=len(res_dates), result_date_min=min(res_dates) if res_dates else None,
                    result_date_max=max(res_dates) if res_dates else None,
                    too_short= (len(f3_dates) < 14))

# shadow_quotes.db availability (read-only URI attempt)
SHADOW_DB = ROOT / 'research' / 'line_movement' / 'shadow_logger' / 'shadow_quotes.db'
shadow_status = 'missing'
if SHADOW_DB.exists():
    shadow_status = 'present'
else:
    shadow_status = 'missing'

# ---------------------------------------------------------------- stage E
# assemble output JSON + MD
out = {}
out['study'] = 'SLQ-040'
out['study_config'] = dict(
    folds=[('F1', ['2023-24'], ['2024-25']), ('F2', ['2023-24', '2024-25'], ['2025-26'])],
    models=['independence', 'gaussian', 'clayton', 'gumbel'],
    cut_grid=CUT_GRID, alpha_grid=ALPHA_GRID,
    nov_excl=['2026-11-28', '2026-11-29'],
    fee_taker=0.07, fee_maker=0.0175,
    fee_rule='ceil(rate*p*(1-p)*100)/100')
out['panel'] = dict(n_pairs_raw=len(recs), n_pairs_after_liquidity=len(P),
                     nov_excl=['2026-11-28', '2026-11-29'])
out['cells'] = []
for r in results:
    dates = list(r['rowdata']['independence']['date'])
    entry = dict(fold=r['fold'], family=r['family'], stratum=r['stratum'], k=r['k'],
                  n_train=r['n_train'], n_test=r['n_test'],
                  date_min=min(dates), date_max=max(dates),
                  n_days=len(set(dates)), n=len(dates),
                  models={m: dict(brier=r['models'][m]['brier'],
                                   logloss=r['models'][m]['logloss'],
                                   ece=r['models'][m]['ece']) for m in MODELS_ALL})
    out['cells'].append(entry)
out['loss_tests'] = tests
out['cutgrid_feas'] = {f"cut={k[0]},alpha={k[1]}": v for k, v in feas_by_cfg.items()}
out['break_even'] = {f"{k[0]}|{k[1]}|{k[2]}": v for k, v in break_even.items()}
out['tickets'] = {f"{k[0]}|{k[1]}|{k[2]}": {kk: vv for kk, vv in v.items()} for k, v in tickets.items()}
out['f3_coverage'] = f3_coverage
out['shadow_quotes_db'] = dict(path=str(SHADOW_DB), status=shadow_status)
out['counts'] = dict(n_cells=len(results), n_loss_tests=len(tests))

json_path = HERE / 'slq040_fbq402_nhl_copula_sign_inversion_audit_corrected_rfq_cut_decomposition.json'
with open(json_path, 'w') as f:
    json.dump(out, f, indent=1, allow_nan=False, default=float)
log(f"wrote {json_path}")
