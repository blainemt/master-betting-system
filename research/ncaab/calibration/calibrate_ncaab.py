#!/usr/bin/env python3
"""NCAAB Kalshi leg calibration v1 (CoS-037). Paper only; read-only on all inputs; writes only research/ncaab/calibration/.

Implements research/ncaab/calibration/PREREG.md (committed ac8eabbf0 before any fit).
Run:  python3 research/ncaab/calibration/calibrate_ncaab.py
Outputs: results.json, tables.md, ncaab_calibrator_v1.json, oos_legs.parquet (walk-forward OOS predictions)
"""
import json, math, sys
from datetime import datetime, timezone
from pathlib import Path
import numpy as np, pandas as pd
from scipy.optimize import minimize
from sklearn.isotonic import IsotonicRegression

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / 'research/ncaab/calibration'
QUOTES = ROOT / 'research/cbb_track_2026-11-30/shadow/quotes.jsonl'
SCORED = ROOT / 'research/cbb_track_2026-11-30/data/scored_contracts.parquet'
SETTLED = ROOT / 'research/ncaab/capture/settled_last_pretip.parquet'
FAM = {'winner': 'GAME', 'spread': 'SPREAD', 'total': 'TOTAL'}
GROUPS = [f'{f}_{s}' for f in ('GAME', 'SPREAD', 'TOTAL') for s in ('YES', 'NO')]
EPS = 1e-4
FEE = 0.07
B = 2000
MIN_TRAIN_LEGS, MIN_TRAIN_GAMES = 200, 50
BINS = [(0.80, 0.85), (0.85, 0.90), (0.90, 0.95), (0.95, 1.0001)]
BANDS = [0.80, 0.85, 0.90, 0.95]
BARRED = (pd.Timestamp('2026-11-28').date(), pd.Timestamp('2026-11-29').date())
FWD_START = pd.Timestamp('2026-12-01').date()


def logit(p):
    p = np.clip(np.asarray(p, float), EPS, 1 - EPS)
    return np.log(p / (1 - p))


def sig(z):
    return 1 / (1 + np.exp(-np.clip(z, -35, 35)))


def pt_date(s):
    return pd.to_datetime(s, utc=True, format='ISO8601').dt.tz_convert('America/Los_Angeles').dt.date


# ---------------------------------------------------------------- data
def load_fwd(meta):
    keep = ('observed_at', 'start_utc', 'game_id', 'ticker', 'family', 'model_p', 'yes_ask', 'yes_bid', 'no_ask', 'model_id')
    rows, bad = [], 0
    with open(QUOTES) as f:
        for line in f:
            try:
                r = json.loads(line)
            except Exception:
                bad += 1; continue
            if r.get('record_type') != 'quote' or r.get('model_p') is None:
                continue
            rows.append(tuple(r.get(k) for k in keep))
    q = pd.DataFrame(rows, columns=keep)
    meta['fwd_quote_rows_with_model_p'] = len(q); meta['fwd_bad_json_lines'] = bad
    meta['fwd_model_ids'] = sorted(q.model_id.dropna().unique().tolist())
    q['obs'] = pd.to_datetime(q.observed_at, utc=True, format='ISO8601')
    q['st'] = pd.to_datetime(q.start_utc, utc=True, format='ISO8601')
    q = q[q.obs < q.st]
    q = q.sort_values('obs').groupby('ticker', as_index=False).tail(1)
    q['date'] = q.st.dt.tz_convert('America/Los_Angeles').dt.date
    meta['fwd_pretip_tickers'] = int(len(q))
    meta['fwd_pre_window_tickers_dropped(<Dec1)'] = int((q.date < FWD_START).sum())
    q = q[q.date >= FWD_START]
    s = pd.read_parquet(SETTLED, columns=['ticker', 'outcome', 'game_id', 'ya'])
    m = q.merge(s.rename(columns={'game_id': 'game_id_s', 'ya': 'ya_capture'}), on='ticker', how='left')
    meta['fwd_tickers_no_settled_outcome_dropped'] = int(m.outcome.isna().sum())
    m = m[m.outcome.notna()].copy()
    gid_mismatch = int((m.game_id.astype('int64') != m.game_id_s.astype('int64')).sum())
    meta['fwd_game_id_mismatch_vs_settle'] = gid_mismatch
    meta['fwd_yes_ask_vs_capture_median_absdiff'] = float((m.yes_ask - m.ya_capture).abs().median())
    m['lag_min'] = (m.st - m.obs).dt.total_seconds() / 60
    out = pd.DataFrame(dict(split='FWD', family=m.family.map(FAM), game_id=m.game_id.astype('int64').astype(str), ticker=m.ticker,
                            date=m.date, p_yes=m.model_p.astype(float), ya=m.yes_ask.astype(float), na=m.no_ask.astype(float),
                            y=m.outcome.astype(int), lag_min=m.lag_min))
    return out


def load_scored(meta):
    d = pd.read_parquet(SCORED)
    d['date'] = pt_date(d.start_utc)
    meta['scored_rows'] = int(len(d))
    meta['scored_barred_rows_dropped'] = int(d.date.isin(BARRED).sum())
    d = d[~d.date.isin(BARRED)]
    split = np.where(d.phase == 'development', 'DEV', 'NOV')
    out = pd.DataFrame(dict(split=split, family=d.family.map(FAM), game_id=d.game_id.astype(str), ticker=d.ticker, date=d.date,
                            p_yes=d.model.astype(float), ya=d.ask.astype(float), na=1 - d.bid.astype(float), y=d.y.astype(int), lag_min=np.nan))
    return out


def to_legs(c):
    yes = c.assign(side='YES', p=c.p_yes, a=c.ya, yy=c.y)
    no = c.assign(side='NO', p=1 - c.p_yes, a=c.na, yy=1 - c.y)
    L = pd.concat([yes, no], ignore_index=True)
    L['group'] = L.family + '_' + L.side
    L = L[L.p >= 0.5].drop(columns=['y']).rename(columns={'yy': 'y'})
    L['a_ok'] = (L.a > 0) & (L.a < 1)
    return L.reset_index(drop=True)


# ---------------------------------------------------------------- calibrators
def fit_logistic(X, y):
    X1 = np.column_stack([np.ones(len(X)), X])
    def f(w):
        z = X1 @ w; p = sig(z)
        ll = -np.sum(y * np.log(np.clip(p, 1e-12, 1)) + (1 - y) * np.log(np.clip(1 - p, 1e-12, 1)))
        return ll, X1.T @ (p - y)
    w0 = np.zeros(X1.shape[1]); w0[1] = 1.0
    r = minimize(f, w0, jac=True, method='BFGS')
    return r.x


def feats(method, p, a=None):
    if method == 'platt': return logit(p)[:, None]
    if method == 'beta':
        pc = np.clip(p, EPS, 1 - EPS); return np.column_stack([np.log(pc), -np.log(1 - pc)])
    if method == 'anchor': return np.column_stack([logit(p), logit(a)])
    raise ValueError(method)


def fit_method(method, tr):
    if method == 'iso':
        ir = IsotonicRegression(y_min=0.01, y_max=0.99, out_of_bounds='clip').fit(tr.p.values, tr.y.values)
        return ir
    if method == 'anchor':
        tr = tr[tr.a_ok]
        if len(tr) < MIN_TRAIN_LEGS: return None
    return fit_logistic(feats(method, tr.p.values, tr.a.values if method == 'anchor' else None), tr.y.values.astype(float))


def apply_method(method, w, te):
    if w is None: return np.full(len(te), np.nan)
    if method == 'iso': return w.predict(te.p.values)
    X = feats(method, te.p.values, te.a.values if method == 'anchor' else None)
    out = sig(np.column_stack([np.ones(len(X)), X]) @ w)
    if method == 'anchor': out = np.where(te.a_ok.values, out, np.nan)
    return out


METHODS = ['platt', 'beta', 'iso', 'anchor']


def walk_forward(L, meta):
    test_dates = sorted(L[L.split.isin(['NOV', 'FWD'])].date.unique())
    parts, skipped = [], []
    for D in test_dates:
        te_all = L[L.date == D]
        for g in GROUPS:
            te = te_all[te_all.group == g]
            if te.empty: continue
            tr = L[(L.group == g) & (L.date < D)]
            te = te.copy()
            if len(tr) < MIN_TRAIN_LEGS or tr.game_id.nunique() < MIN_TRAIN_GAMES:
                skipped.append(dict(date=str(D), group=g, n_test=len(te), n_train=len(tr)))
                for m in METHODS: te[f'cal_{m}'] = np.nan
            else:
                for m in METHODS:
                    te[f'cal_{m}'] = apply_method(m, fit_method(m, tr), te)
            te['n_train'] = len(tr)
            parts.append(te)
    meta['wf_test_dates'] = [str(d) for d in test_dates]
    meta['wf_skipped_group_dates'] = skipped
    return pd.concat(parts, ignore_index=True)


# ---------------------------------------------------------------- metrics
def brier(p, y): return float(np.mean((p - y) ** 2))
def ll(p, y):
    p = np.clip(p, 1e-4, 1 - 1e-4); return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def cluster_ci(df, num, den=None, seed=0):
    """game-clustered bootstrap 95% CI of sum(num)/sum(den) (den default = count)."""
    if df.empty: return (np.nan, np.nan)
    g = df.groupby('game_id')
    sn = g[num].sum().values if isinstance(num, str) else g.apply(num).values
    sd = g.size().values.astype(float) if den is None else g[den].sum().values
    rng = np.random.default_rng(seed)
    G = len(sn)
    idx = rng.integers(0, G, size=(B, G))
    W = np.stack([np.bincount(idx[b], minlength=G) for b in range(B)]).astype(float)
    st = (W @ sn) / (W @ sd)
    return (float(np.quantile(st, 0.025)), float(np.quantile(st, 0.975)))


def ece(p, y, k=10):
    b = np.minimum((p * k).astype(int), k - 1); e = 0.0; mx = 0.0
    for i in range(k):
        m = b == i
        if m.sum():
            d = abs(p[m].mean() - y[m].mean()); e += m.mean() * d
            if m.sum() >= 30: mx = max(mx, d)
    return float(e), float(mx)


def band_stats(df, col):
    if df.empty:
        return dict(n=0, games=0, dates=0)
    d = df.copy()
    d['_r'] = np.where(d.a_ok, (d.y - d.a - FEE * d.a * (1 - d.a)) * 100, np.nan)
    hit = float(d.y.mean()); mc = float(d[col].mean())
    lo, hi = cluster_ci(d, 'y')
    res = dict(n=int(len(d)), games=int(d.game_id.nunique()), dates=int(d.date.nunique()), mean_cal=round(mc, 4), hit=round(hit, 4),
               hit_ci=[round(lo, 4), round(hi, 4)], hit_minus_cal=round(hit - mc, 4), mean_raw=round(float(d.p.mean()), 4))
    a = d[d.a_ok]
    if len(a):
        a = a.copy(); a['_bd'] = (a[col] - a.y) ** 2 - (a.a - a.y) ** 2
        res.update(n_ask=int(len(a)), mean_ask=round(float(a.a.mean()), 4), hit_minus_ask=round(float(a.y.mean() - a.a.mean()), 4),
                   brier_cal_minus_ask=round(float(a._bd.mean()), 5), brier_cal_minus_ask_ci=[round(x, 5) for x in cluster_ci(a, '_bd')],
                   r_cents=round(float(a._r.mean()), 2), r_ci=[round(x, 2) for x in cluster_ci(a, '_r')])
    return res


def group_eval(df, col):
    d = df[df[col].notna()]
    if d.empty: return dict(n=0)
    p, c, y = d.p.values, d[col].values, d.y.values.astype(float)
    e, mx = ece(c, y); e_raw, mx_raw = ece(p, y)
    res = dict(n=int(len(d)), games=int(d.game_id.nunique()), dates=int(d.date.nunique()),
               brier_raw=round(brier(p, y), 5), brier_cal=round(brier(c, y), 5), ll_raw=round(ll(p, y), 5), ll_cal=round(ll(c, y), 5),
               ece_cal=round(e, 4), maxbin_err_cal=round(mx, 4), ece_raw=round(e_raw, 4), maxbin_err_raw=round(mx_raw, 4))
    dd = d.copy(); dd['_bd'] = (dd[col] - dd.y) ** 2 - (dd.p - dd.y) ** 2
    res['brier_cal_minus_raw_ci'] = [round(x, 5) for x in cluster_ci(dd, '_bd')]
    a = d[d.a_ok]
    if len(a):
        res['ask_subset'] = dict(n=int(len(a)), brier_cal=round(brier(a[col].values, a.y.values), 5), brier_raw=round(brier(a.p.values, a.y.values), 5),
                                 brier_ask=round(brier(a.a.values, a.y.values), 5))
    res['bins'] = {f'{lo:.2f}-{min(hi,1):.2f}': band_stats(d[(d[col] >= lo) & (d[col] < hi)], col) for lo, hi in BINS}
    res['bands'] = {f'>={b:.2f}': band_stats(d[d[col] >= b], col) for b in BANDS}
    res['raw_bands'] = {f'raw>={b:.2f}': band_stats(d[d.p >= b], 'p') for b in BANDS}
    nights = []
    for D, x in d.groupby('date'):
        if len(x) >= 30:
            bc, br, lc, lr = brier(x[col].values, x.y.values), brier(x.p.values, x.y.values), ll(x[col].values, x.y.values), ll(x.p.values, x.y.values)
            nights.append(dict(date=str(D), n=int(len(x)), pass_=bool(bc < br and lc < lr), brier_cal=round(bc, 5), brier_raw=round(br, 5)))
    res['nights'] = nights
    return res


def overconf_test(b, min_n=100, min_g=40):
    if b.get('n', 0) < min_n or b.get('games', 0) < min_g: return 'insufficient'
    return 'pass' if b['hit_ci'][1] >= b['mean_cal'] else 'fail'


def gates(ev):
    f, fr, nv = ev['FWD'], ev['FWD_FRESH'], ev['NOV']
    G = {}
    G['G0'] = 'pass' if (f.get('dates', 0) >= 14 and f.get('n', 0) >= 300 and f.get('games', 0) >= 100) else 'insufficient'
    if f.get('n', 0) == 0:
        return G, 'TOO_SHORT'
    agg = f['brier_cal'] < f['brier_raw'] and f['ll_cal'] < f['ll_raw']
    G['G1'] = 'pass' if (agg and all(n['pass_'] for n in f['nights'])) else 'fail'
    G['G1_detail'] = dict(aggregate=agg, nights_eval=len(f['nights']), nights_failed=[n['date'] for n in f['nights'] if not n['pass_']])
    b80 = f['bands']['>=0.80']
    t = overconf_test(b80)
    G['G2'] = t if t != 'pass' else ('pass' if b80['hit_minus_cal'] >= -0.02 else 'fail')
    G['G3'] = overconf_test(nv['bands']['>=0.80']) if nv.get('n', 0) else 'insufficient'
    G['G4'] = overconf_test(fr['bands']['>=0.80']) if fr.get('n', 0) else 'insufficient'
    b90 = f['bands']['>=0.90']
    if b90.get('n', 0) < 100 or b90.get('games', 0) < 40 or b90.get('dates', 0) < 10:
        G['G5'] = 'insufficient'
    else:
        G['G5'] = 'pass' if (b90['hit_minus_cal'] >= -0.01 and b90['hit_ci'][1] >= b90['mean_cal'] and b90['hit_ci'][0] >= 0.85) else 'fail'
    core = [G[k] for k in ('G1', 'G2', 'G3', 'G4')]
    if G['G0'] != 'pass': st = 'TOO_SHORT'
    elif 'fail' in core: st = 'FAIL'
    elif 'insufficient' in core: st = 'TOO_SHORT'
    else: st = 'CERTIFIED_90' if G['G5'] == 'pass' else 'CERTIFIED_80'
    return G, st


def main():
    meta = dict(run_at_utc=datetime.now(timezone.utc).isoformat(), prereg='research/ncaab/calibration/PREREG.md (commit ac8eabbf0)')
    C = pd.concat([load_scored(meta), load_fwd(meta)], ignore_index=True)
    meta['contracts_by_split'] = C.groupby('split').agg(n=('y', 'size'), games=('game_id', 'nunique'), d0=('date', 'min'), d1=('date', 'max')).astype(str).to_dict('index')
    L = to_legs(C)
    meta['eligible_legs_by_split_group'] = {f'{k[0]}|{k[1]}': int(v) for k, v in L.groupby(['split', 'group']).size().items()}
    W = walk_forward(L, meta)
    W.to_parquet(OUT / 'oos_legs.parquet', index=False)
    R = {}
    for g in GROUPS:
        R[g] = {}
        for m in METHODS:
            col = f'cal_{m}'; x = W[W.group == g]
            ev = dict(FWD=group_eval(x[x.split == 'FWD'], col), FWD_FRESH=group_eval(x[(x.split == 'FWD') & (x.lag_min <= 60)], col),
                      NOV=group_eval(x[x.split == 'NOV'], col))
            if m == 'platt':
                ev['gates'], ev['status'] = gates(ev)
            else:
                ev['gates'], ev['status_if_certifiable'] = gates(ev)
            R[g][m] = ev
    # final production-candidate fit (M1) on all eligible non-barred legs
    cal = dict(name='ncaab_calibrator_v1', method='platt: p_cal = sigmoid(a + b*logit(p_raw_side)); p_raw_side = model p of the bought side',
               model_id=meta['fwd_model_ids'], applies_when='raw side p >= 0.50 (group domain); outside the domain or uncertified group -> UNCALIBRATED',
               prereg=meta['prereg'], fitted_at_utc=meta['run_at_utc'], paper_only=True, groups={})
    for g in GROUPS:
        tr = L[L.group == g]
        w = fit_method('platt', tr)
        st = R[g]['platt']['status']
        cal['groups'][g] = dict(a=float(w[0]), b=float(w[1]), n_train=int(len(tr)), n_train_games=int(tr.game_id.nunique()),
                                train_window=[str(tr.date.min()), str(tr.date.max())], train_splits=sorted(tr.split.unique().tolist()),
                                status=st, certified=st.startswith('CERTIFIED'), max_certified_p=(None if not st.startswith('CERTIFIED') else (1.0 if st == 'CERTIFIED_90' else 0.8999)),
                                gates=R[g]['platt']['gates'], oos_fwd=R[g]['platt']['FWD'] | dict(nights=None))
    for fam in ('1H', '1HSPREAD', '1HTOTAL', 'TEAMTOTAL'):
        for s in ('YES', 'NO'):
            cal['groups'][f'{fam}_{s}'] = dict(status='NOT_AVAILABLE', certified=False, reason='no served model p for this Kalshi series (shadow model prices GAME/SPREAD/TOTAL only)')
    json.dump(cal, open(OUT / 'ncaab_calibrator_v1.json', 'w'), indent=1, default=str)
    json.dump(dict(meta=meta, results=R), open(OUT / 'results.json', 'w'), indent=1, default=str)
    print(json.dumps(meta, indent=1, default=str)[:4000])
    for g in GROUPS:
        print(g, R[g]['platt']['status'], {k: v for k, v in R[g]['platt']['gates'].items()})


if __name__ == '__main__':
    main()
