#!/usr/bin/env python3
"""FBQ-160: markup-aware ticket architecture x sizing portfolio compounding ($10 start).

Read-only research. No SQLite is opened. Inputs:
  data/real_kalshi_combos.jsonl                         (RFQ markup fit; read-only)
  research/freebuff_runs/fs_parlay_legs.parquet         (walk-forward OOS legs, 2023-24..2025-26)
  research/freebuff_runs/fs_parlay_forward_legs.parquet (Dec 2026 forward, real kalshi_ask)

Pipeline (all pre-registered in the report):
  1. RFQ markup H = filled_allin_mult / posted_mult ~ a + b*n_legs + c*conc  (rows dated 2026-11-28/29 dropped)
     conc = legs in most-loaded game when known (dict games), else n_legs / n_distinct_games proxy.
  2. Leg model: LightGBM trained ONLY on prior seasons (F1: 23-24 -> 24-25; F2: 23-24..24-25 -> 25-26).
     Excluded feature families: same-game / closing / settlement-adjacent columns (see FEAT_EXCL).
  3. Tickets per slate (<=5 tickets/date) for 6 architectures; p_joint = prod p_i (independence assumed);
     price a_eff = prod(ask_i)/H(K,conc) for K>=2 (RFQ combo), singles H=1; fee = ceil(7a(1-a))/100.
  4. Sizing: flat $1 per ticket; fractional Kelly 0.10 / 0.25 of f* = (p-c)/(1-c) per ticket, sum capped at 1.
  5. Bankroll: <redacted> start; 1000 date-block bootstrap trajectories + chronological path.
  6. ROI = sum(y-c)/sum(c); game- and date-clustered bootstrap CIs (2000 draws); BH and Holm over all tests.
"""
from __future__ import annotations

import json
import math
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
import lightgbm as lgb

ROOT = Path('/workspace/master-betting')
OUT = ROOT / 'research' / 'freebuff_runs'
WORK = OUT / 'fbq160_work'
EVAL_DIR = WORK / 'eval'
WORK.mkdir(exist_ok=True)
EVAL_DIR.mkdir(exist_ok=True)
STEM = 'fbq160_rfq_markup_aware_ticket_portfolio_compounding'

SEED = 20261217
B_BOOT = 2000
B_TRAJ = 1000
EXCL_DATES = {'2026-11-28', '2026-11-29'}
MIN_LEG_EDGE = 0.05          # pre-registered eligibility: p_model - ask >= 0.05
ASK_LO, ASK_HI = 0.02, 0.98
MAX_T_PER_SLATE = 5          # pre-registered cap on tickets per date
MAX_CORR_PER_SLATE = 2
BANK0 = 10.0
KELLY = {'flat': None, 'k10': 0.10, 'k25': 0.25}
ARCHS = ['a_K1_singles', 'b_K2_cross', 'c_K3_cross', 'd_K5_cross', 'e_K3_corr1pair', 'f_RR2of4']
FEAT_EXCL = {'f_p_model', 'f_p_market', 'f_shifts', 'f_toi', 'f_pp_toi', 'f_toi_trend', 'f_snap',
             'f_target_share', 'f_wopr', 'f_route', 'f_close_ml', 'f_close_tot', 'f_implied',
             'f_spread', 'f_total', 'f_abs_spread'}
TEST_FOLDS = {
    'F1': {'train': ['2023-24'], 'test': '2024-25'},
    'F2': {'train': ['2023-24', '2024-25'], 'test': '2025-26'},
}
rng = np.random.default_rng(SEED)


def fee_pc(a: float) -> float:
    """Kalshi taker fee per $1-face contract: ceil(7*a*(1-a)) cents."""
    return math.ceil(round(7.0 * a * (1.0 - a), 9)) / 100.0


def bh_adjust(p):
    p = np.asarray(p, float)
    n = len(p)
    if n == 0:
        return p
    o = np.argsort(p)
    r = p[o] * n / np.arange(1, n + 1)
    r = np.minimum.accumulate(r[::-1])[::-1]
    out = np.empty(n)
    out[o] = np.clip(r, 0, 1)
    return out


def holm_adjust(p):
    p = np.asarray(p, float)
    n = len(p)
    if n == 0:
        return p
    o = np.argsort(p)
    r = p[o] * (n - np.arange(n))
    r = np.maximum.accumulate(r)
    out = np.empty(n)
    out[o] = np.clip(r, 0, 1)
    return out


# ---------------------------------------------------------------- 1. RFQ markup fit
def fit_markup():
    recs = []
    with open(ROOT / 'data' / 'real_kalshi_combos.jsonl') as fh:
        for line in fh:
            r = json.loads(line)
            fa, po, n = r.get('filled_allin_mult'), r.get('posted_mult'), r.get('n_legs')
            if not (fa and po and n):
                continue
            d = str(r.get('ts_pt', ''))[:10]
            if d in EXCL_DATES:
                continue
            g = r.get('games')
            if isinstance(g, dict) and g:
                ng, conc, exact = len(g), float(max(g.values())), 1
            elif isinstance(g, list) and g:
                ng = len(g)
                conc, exact = float(n) / ng, 0
            else:
                continue
            recs.append(dict(date=d, n=float(n), conc=conc, exact=exact,
                             y=math.log(float(fa) / float(po))))
    df = pd.DataFrame(recs)
    X = np.column_stack([np.ones(len(df)), df.n.values, df.conc.values])
    y = df.y.values
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    dates = df.date.unique()
    bs = []
    idx_by_date = {d: np.where(df.date.values == d)[0] for d in dates}
    for _ in range(B_BOOT):
        pick = rng.choice(dates, size=len(dates), replace=True)
        idx = np.concatenate([idx_by_date[d] for d in pick])
        bb, *_ = np.linalg.lstsq(X[idx], y[idx], rcond=None)
        bs.append(bb)
    bs = np.array(bs)
    ci = np.percentile(bs, [2.5, 97.5], axis=0)
    return dict(
        n_rows=int(len(df)), n_exact_conc=int(df.exact.sum()), n_dates=int(len(dates)),
        coef={'const': float(beta[0]), 'n_legs': float(beta[1]), 'conc': float(beta[2])},
        ci95_date_cluster={'const': ci[:, 0].tolist(), 'n_legs': ci[:, 1].tolist(), 'conc': ci[:, 2].tolist()},
        median_H=float(np.exp(np.median(y))), n_range=[float(df.n.min()), float(df.n.max())],
        slq012_claim={'conc_max_on_log_fill_fair': -0.1262, 'n_legs_on_log_fill_fair': -0.3381},
    )


def make_H(coef):
    def H(K, conc):
        if K <= 1:
            return 1.0
        v = coef['const'] + coef['n_legs'] * K + coef['conc'] * conc
        return float(min(1.0, max(0.02, math.exp(v))))
    return H


# ---------------------------------------------------------------- 2. leg model
def load_legs():
    schema = pq.read_schema(OUT / 'fs_parlay_legs.parquet')
    fcols = [c for c in schema.names if c.startswith('f_') and c not in FEAT_EXCL]
    base = ['sport', 'season', 'date', 'gid', 'player_key', 'line', 'alt_dist', 'ask', 'fair', 'hit', 'price_source']
    df = pd.read_parquet(OUT / 'fs_parlay_legs.parquet', columns=base + fcols)
    df['date'] = df['date'].astype(str).str[:10]
    df = df[~df.date.isin(EXCL_DATES)]
    df['sport_code'] = df['sport'].astype('category').cat.codes
    feats = fcols + ['ask', 'fair', 'alt_dist', 'line', 'sport_code']
    return df, feats


def fit_predict(train, test, feats):
    m = lgb.LGBMClassifier(n_estimators=300, learning_rate=0.03, num_leaves=31,
                           min_child_samples=300, subsample=0.8, subsample_freq=1,
                           colsample_bytree=0.8, random_state=SEED, n_jobs=4, verbose=-1)
    m.fit(train[feats], train['hit'].astype(int))
    return m.predict_proba(test[feats])[:, 1]


# ---------------------------------------------------------------- 3. tickets
def build_tickets(legs, H):
    """legs: DataFrame with date,gid,p,a,y. Returns list of ticket dicts."""
    out = []
    legs = legs.copy()
    legs['edge'] = legs['p'] - legs['a']
    legs['pk'] = legs['pk'].astype(str)
    el = legs[(legs.edge >= MIN_LEG_EDGE) & (legs.a >= ASK_LO) & (legs.a <= ASK_HI)]
    for d, g in el.groupby('date', sort=True):
        cands = sorted(g.itertuples(index=False), key=lambda r: -r.edge)
        for arch in ARCHS:
            if arch == 'a_K1_singles':
                groups = [([c], 1, 1) for c in cands[:MAX_T_PER_SLATE]]
            elif arch in ('b_K2_cross', 'c_K3_cross', 'd_K5_cross'):
                K = {'b_K2_cross': 2, 'c_K3_cross': 3, 'd_K5_cross': 5}[arch]
                groups = [(t, K, 1) for t in pack_cross(cands, K, MAX_T_PER_SLATE)]
            elif arch == 'e_K3_corr1pair':
                groups = [(t, 3, 2) for t in pack_corr(cands, MAX_CORR_PER_SLATE)]
            else:  # RR 2-of-4 across 4 distinct games
                blk = pack_cross(cands, 4, 1)
                groups = []
                if blk:
                    legs4 = blk[0]
                    from itertools import combinations
                    groups = [(list(pr), 2, 1) for pr in combinations(legs4, 2)]
            for t, K, conc in groups:
                out.append(ticket_row(d, arch, t, K, conc, H))
    return out


def pack_cross(cands, K, max_t):
    used = [False] * len(cands)
    out = []
    while len(out) < max_t:
        cur, games = [], set()
        for j, c in enumerate(cands):
            if used[j] or c.gid in games:
                continue
            cur.append(j)
            games.add(c.gid)
            if len(cur) == K:
                break
        if len(cur) < K:
            break
        for j in cur:
            used[j] = True
        out.append([cands[j] for j in cur])
    return out


def pack_corr(cands, max_t):
    """Same-game pair with DIFFERENT player_key (avoids duplicate-event pairs) + 1 leg from another game."""
    used = [False] * len(cands)
    out = []
    while len(out) < max_t:
        byg = {}
        for j, c in enumerate(cands):
            if not used[j]:
                byg.setdefault(c.gid, []).append(j)
        best = None
        for gid, js in byg.items():
            for x in range(len(js)):
                for z in range(x + 1, len(js)):
                    a_, b_ = js[x], js[z]
                    if cands[a_].pk == cands[b_].pk:
                        continue
                    s_ = cands[a_].edge + cands[b_].edge
                    if best is None or s_ > best[0]:
                        best = (s_, gid, [a_, b_])
        if best is None:
            break
        _, gid, pair = best
        third = None
        for j, c in enumerate(cands):
            if not used[j] and c.gid != gid:
                third = j
                break
        if third is None:
            break
        for j in pair + [third]:
            used[j] = True
        out.append([cands[j] for j in pair] + [cands[third]])
    return out


def ticket_row(d, arch, legs_t, K, conc, H):
    a_post = float(np.prod([c.a for c in legs_t]))
    h = H(K, conc) if K >= 2 else 1.0
    a_eff = min(0.99, max(0.01, a_post / h))
    c = a_eff + fee_pc(a_eff)
    p_joint = float(np.prod([c_.p for c_ in legs_t]))
    y = int(np.prod([c_.y for c_ in legs_t]))
    return dict(date=d, arch=arch, gid=str(legs_t[0].gid), gids='|'.join(sorted({str(x.gid) for x in legs_t})),
                K=K, conc=conc, H=h, a_post=a_post, p_price=a_eff, fee=fee_pc(a_eff), cost=c,
                p_joint=p_joint, y=y, leg_p=[float(x.p) for x in legs_t], leg_a=[float(x.a) for x in legs_t])


# ---------------------------------------------------------------- 4. sizing + bankroll
def date_arrays(tickets, sizing, dates):
    """per date: stake_units (for flat: total $ per unit stake), pnl_units (flat: $ pnl per $1/ticket),
    kelly: fraction-of-bankroll return. Returns (stake_d, ret_d)."""
    by = {}
    for t in tickets:
        by.setdefault(t['date'], []).append(t)
    stake = np.zeros(len(dates))
    ret = np.zeros(len(dates))
    for i, d in enumerate(dates):
        ts = by.get(d, [])
        if not ts:
            continue
        if sizing == 'flat':
            stake[i] = len(ts)
            ret[i] = sum(t['y'] / t['cost'] - 1.0 for t in ts)
        else:
            frac = KELLY[sizing]
            fs = np.array([max(0.0, (t['p_joint'] - t['cost']) / (1.0 - t['cost'])) * frac
                           if t['cost'] < 1.0 else 0.0 for t in ts])
            tot = fs.sum()
            if tot > 1.0:
                fs = fs / tot
            ret[i] = sum(f * (t['y'] / t['cost'] - 1.0) for f, t in zip(fs, ts))
            stake[i] = fs.sum()
    return stake, ret


def simulate(tickets, sizing, dates, n_traj=B_TRAJ):
    stake, ret = date_arrays(tickets, sizing, dates)
    T = len(dates)
    # chronological
    B = BANK0
    path = [B]
    for i in range(T):
        if sizing == 'flat':
            sc = 1.0 if stake[i] <= 0 else min(1.0, B / stake[i])
            B = max(0.0, B + sc * ret[i])
        else:
            B = max(0.0, B * (1.0 + ret[i]))
        path.append(B)
    # bootstrap date blocks (resample dates with replacement, length T)
    S = rng.integers(0, T, size=(n_traj, T))
    Bv = np.full(n_traj, BANK0)
    mn = Bv.copy()
    mx = Bv.copy()
    for t in range(T):
        idx = S[:, t]
        if sizing == 'flat':
            st = stake[idx]
            sc = np.where(st > 0, np.minimum(1.0, Bv / np.where(st > 0, st, 1.0)), 1.0)
            Bv = np.maximum(0.0, Bv + sc * ret[idx])
        else:
            Bv = np.maximum(0.0, Bv * (1.0 + ret[idx]))
        mn = np.minimum(mn, Bv)
        mx = np.maximum(mx, Bv)
    logg = np.log(np.maximum(Bv, 1e-9) / BANK0) / T
    return dict(
        chron_final=float(path[-1]), chron_min=float(min(path)),
        boot_median_final=float(np.median(Bv)), boot_p_ruin_lt1=float(np.mean(mn < 1.0)),
        boot_p_reach100=float(np.mean(mx >= 100.0)), boot_p_reach1000=float(np.mean(mx >= 1000.0)),
        boot_p_final_lt1=float(np.mean(Bv < 1.0)),
        boot_geo_growth_per_slate_median=float(np.median(logg)),
        boot_geo_growth_per_slate_mean=float(np.mean(logg)),
        n_slates=T,
    )


def roi_ci(tickets):
    """Ticket ROI = sum(y-c)/sum(c); game- and date-clustered bootstrap, one-sided p for ROI>0 (date)."""
    if not tickets:
        return {}
    y = np.array([t['y'] for t in tickets], float)
    c = np.array([t['cost'] for t in tickets])
    dts = np.array([t['date'] for t in tickets])
    gms = np.array([t['gid'] for t in tickets])
    roi = (y - c).sum() / c.sum()
    out = {'n': len(tickets), 'roi': float(roi), 'hit_rate': float(y.mean()),
           'mean_cost': float(c.mean()), 'mean_p_joint': float(np.mean([t['p_joint'] for t in tickets]))}
    for name, keys in (('game', gms), ('date', dts)):
        uniq, inv = np.unique(keys, return_inverse=True)
        k = len(uniq)
        sy = np.bincount(inv, weights=y - c, minlength=k)
        sc = np.bincount(inv, weights=c, minlength=k)
        W = rng.multinomial(k, np.full(k, 1.0 / k), size=B_BOOT).astype(float)
        boot = (W @ sy) / (W @ sc)
        lo, hi = np.percentile(boot, [2.5, 97.5])
        out[f'ci95_{name}'] = [float(lo), float(hi)]
        if name == 'date':
            out['p_roi_gt0_date'] = float(max(1.0 / B_BOOT, np.mean(boot <= 0)))
    return out


def required_edge(tickets):
    """Uniform per-leg win-prob uplift u making prod(p_i+u)=cost on each ticket; mean over tickets."""
    us, realized = [], []
    for t in tickets:
        p = np.array(t['leg_p']); c = t['cost']
        lo, hi = -0.6, 0.6
        for _ in range(60):
            mid = 0.5 * (lo + hi)
            v = np.prod(np.clip(p + mid, 1e-6, 1 - 1e-6))
            if v < c:
                lo = mid
            else:
                hi = mid
        us.append(0.5 * (lo + hi))
        realized.append(float(np.mean(p - np.array(t['leg_a']))))
    # required leg-level edge (p - ask, pp) = realized mean leg edge + uniform uplift needed for ticket breakeven
    realized_mean = float(np.mean(realized))
    u_mean = float(np.mean(us))
    return dict(required_leg_edge_pp=float(100 * (realized_mean + u_mean)),
                realized_mean_leg_edge_pp=float(100 * realized_mean),
                uplift_needed_pp=float(100 * u_mean))


def write_preds(tickets, path):
    rows = [dict(outcome=t['y'], date=t['date'], gid=t['gid'], p_market=round(t['p_price'], 6),
                 p_model=round(t['p_joint'], 6), arch=t['arch']) for t in tickets]
    pd.DataFrame(rows).to_csv(path, index=False)


def run_eval(preds_path, variant):
    cmd = [sys.executable, str(OUT / 'frozen_evaluator.py'), 'eval', '--preds', str(preds_path),
           '--study-id', 'FBQ-160', '--variant-id', variant]
    r = subprocess.run(cmd, capture_output=True, text=True, cwd=str(ROOT))
    (EVAL_DIR / f'{variant}.txt').write_text(r.stdout + '\n--stderr--\n' + r.stderr)
    return r.returncode


def main():
    res = {'study': 'FBQ-160', 'seed': SEED}
    markup = fit_markup()
    res['rfq_markup'] = markup
    H = make_H(markup['coef'])
    res['H_table'] = {f'K{K}_conc{c}': round(H(K, c), 4) for K in (2, 3, 4, 5) for c in (1, 2)}

    legs, feats = load_legs()
    res['legs_rows'] = int(len(legs))
    res['legs_by_season'] = legs.groupby('season').size().astype(int).to_dict()
    res['feature_count'] = len(feats)
    res['feature_excluded'] = sorted(FEAT_EXCL)

    variants = {}
    all_tickets = {}
    folds_info = {}
    for fold, spec in TEST_FOLDS.items():
        train = legs[legs.season.isin(spec['train'])]
        test = legs[legs.season == spec['test']].copy()
        tr_g = set(zip(train.sport, train.gid.astype(str)))
        te_g = set(zip(test.sport, test.gid.astype(str)))
        overlap = len(tr_g & te_g)
        folds_info[fold] = dict(train_seasons=spec['train'], test_season=spec['test'],
                                n_train=int(len(train)), n_test=int(len(test)),
                                gid_overlap=int(overlap), train_gids=len(tr_g), test_gids=len(te_g))
        if overlap != 0:
            raise RuntimeError(f'gid overlap {overlap} in {fold}')
        test['p'] = fit_predict(train, test, feats)
        test['pk'] = test['player_key'].astype(str)
        test['a'] = test['ask'].astype(float)
        test['y'] = test['hit'].astype(int)
        test['gid'] = test['gid'].astype(str)
        test['date'] = test['date'].astype(str)
        # leg-level diagnostics (vs proxy ask)
        el = test[(test.p - test.a >= MIN_LEG_EDGE)]
        folds_info[fold]['leg_calibration'] = dict(
            n_eligible=int(len(el)), mean_p=float(el.p.mean()), mean_hit=float(el.y.mean()),
            mean_ask=float(el.a.mean()),
            brier_model=float(np.mean((test.p - test.y) ** 2)),
            brier_ask=float(np.mean((test.a - test.y) ** 2)))
        dates = sorted(test.date.unique())
        tk = build_tickets(test[['date', 'gid', 'p', 'a', 'y', 'pk']], H)
        all_tickets[fold] = (tk, dates)
    res['folds'] = folds_info

    # pooled OOS
    pooled_tk = all_tickets['F1'][0] + all_tickets['F2'][0]
    pooled_dates = sorted(set(all_tickets['F1'][1]) | set(all_tickets['F2'][1]))
    slices = {'F1_2024-25': (all_tickets['F1'][0], all_tickets['F1'][1]),
              'F2_2025-26': (all_tickets['F2'][0], all_tickets['F2'][1]),
              'pooled_OOS': (pooled_tk, pooled_dates)}
    headline_variant = 'c_K3_cross__flat'
    tests = []
    results = {}
    for sl, (tk, dates) in slices.items():
        for arch in ARCHS:
            tk_a = [t for t in tk if t['arch'] == arch]
            if not tk_a:
                continue
            for sizing in KELLY:
                key = f'{sl}|{arch}|{sizing}'
                # per-arch dates to keep simulation on the same slate calendar
                sim = simulate(tk_a, sizing, dates)
                roi = roi_ci(tk_a)
                sim.update(roi)
                sim['required_edge'] = required_edge(tk_a)
                results[key] = sim
                tests.append(key)
                pv = f'fbq160_{sl}_{arch}_{sizing}'.replace('|', '_')
                variant = f'{arch}__{sizing}__{sl}'
                wp = WORK / f'preds_{variant}.csv'
                write_preds(tk_a, wp)
                all_tickets[variant] = tk_a

    # headline canonical preds
    head_tk = [t for t in pooled_tk if t['arch'] == 'c_K3_cross']
    write_preds(head_tk, OUT / f'{STEM}_preds.csv')
    res['headline_key'] = 'pooled_OOS|c_K3_cross|flat'

    # forward zero-refit sanity (Dec 1-16 2026, real kalshi_ask, stored f_p_model)
    fwd = pd.read_parquet(OUT / 'fs_parlay_forward_legs.parquet',
                          columns=['sport', 'date', 'gid', 'player_key', 'ask', 'hit', 'f_p_model', 'price_source'])
    fwd['date'] = fwd['date'].astype(str).str[:10]
    fwd = fwd[(fwd.price_source == 'kalshi_ask') & (~fwd.date.isin(EXCL_DATES)) & fwd.f_p_model.notna()]
    fwd = fwd.assign(p=fwd.f_p_model.astype(float), a=fwd.ask.astype(float),
                     y=fwd.hit.astype(int), gid=fwd.gid.astype(str))
    fdates = sorted(fwd.date.unique())
    fwd['pk'] = fwd['player_key'].astype(str)
    ftk = build_tickets(fwd[['date', 'gid', 'p', 'a', 'y', 'pk']], H)
    fres = {}
    for arch in ARCHS:
        tk_a = [t for t in ftk if t['arch'] == arch]
        if not tk_a:
            continue
        for sizing in KELLY:
            sim = simulate(tk_a, sizing, fdates)
            sim.update(roi_ci(tk_a))
            sim['required_edge'] = required_edge(tk_a)
            fres[f'{arch}|{sizing}'] = sim
            variant = f'{arch}__{sizing}__fwd_dec2026'
            write_preds(tk_a, WORK / f'preds_{variant}.csv')
    res['forward_dec2026'] = dict(n_legs=int(len(fwd)), n_dates=len(fdates), results=fres,
                                  note='stored f_p_model (not walk-forward refit); kalshi_ask; zero refit')

    # BH/Holm over EVERY ROI test run (historical slices + forward sanity), all sizings/archs
    fkeys = [f'FWD|{k}' for k in fres]
    all_keys = tests + fkeys
    pv = np.array([results[k]['p_roi_gt0_date'] for k in tests] + [fres[k[4:]]['p_roi_gt0_date'] for k in fkeys])
    qbh = bh_adjust(pv)
    qh = holm_adjust(pv)
    for k, q1, q2 in zip(all_keys, qbh, qh):
        tgt = results[k] if k in results else fres[k[4:]]
        tgt['bh_q'] = float(q1)
        tgt['holm_p'] = float(q2)
    res['results'] = results
    res['n_tests_total'] = len(all_keys)
    res['n_tests_historical'] = len(tests)
    res['n_tests_forward'] = len(fkeys)

    with open(OUT / f'{STEM}.json', 'w') as fh:
        json.dump(res, fh, indent=2, default=float)
    print('WROTE', OUT / f'{STEM}.json')


if __name__ == '__main__':
    main()
