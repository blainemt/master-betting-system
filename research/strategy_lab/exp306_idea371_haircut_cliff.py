#!/usr/bin/env python3
"""Exp 306 / IDEA-371 + V-371a:
- IDEA-371: Regress pct_of_posted on ln(posted_mult), n_legs, I(posted_mult >= 500), quotes_seen, and
  chosen_quote_age_s with HC1 SEs, date-clustered CR1 SEs, and date-clustered bootstrap 90% CIs to test
  whether auction wait/competition explains the drop or a >=500x maker haircut cliff remains.
- V-371a: Compare expected payout per $1 of one 1000x ticket vs two sequential ~31.6x rollover tickets
  (and two parallel ~31.6x-100x tickets) across the 500x+ haircut cliff under fair, negative-vig, and
  positive-edge leg assumptions.

Paper/offline only. READ-ONLY on data/real_kalshi_combos.jsonl. No DB, no network, no orders.
Usage (repo root):  python3 research/strategy_lab/exp306_idea371_haircut_cliff.py
"""
import collections
import datetime
import json
import math
import os
import random
import sys
import numpy as np

R = '/workspace/master-betting'
SRC = f'{R}/data/real_kalshi_combos.jsonl'
OUT = f'{R}/research/strategy_lab/exp306_idea371_results.json'
BARRED = {'2026-11-28', '2026-11-29'}
B = 4000
SEED = 371


def pt_now():
    return datetime.datetime.now().astimezone().isoformat(timespec='seconds')


def ptime(r):
    return str(r.get('ts_pt') or r.get('placed_at') or r.get('fill_pt') or '')


def is_live(r):
    for k in ('live_in_game', 'live_ingame', 'in_game'):
        if r.get(k) is True:
            return True
    tag = str(r.get('tag') or r.get('ticket_id') or '').upper()
    if 'LIVE' in tag:
        return True
    g = json.dumps(r.get('gate') or '')
    return 'LIVE_IN_GAME' in g


def ols_fit(y, X, col_names, dates, seed=SEED, b_iters=B):
    """OLS with HC1 robust SEs, date-clustered CR1 SEs, and date-clustered bootstrap 90% CIs."""
    y = np.asarray(y, dtype=float)
    X = np.asarray(X, dtype=float)
    n, k = X.shape
    if n <= k:
        return dict(error=f'insufficient_n (n={n}, k={k})')
    XtX = X.T @ X
    if np.linalg.cond(XtX) > 1e12:
        beta = np.linalg.pinv(X) @ y
        XtX_inv = np.linalg.pinv(XtX)
    else:
        XtX_inv = np.linalg.inv(XtX)
        beta = XtX_inv @ (X.T @ y)
    resid = y - X @ beta
    tss = float(np.sum((y - np.mean(y)) ** 2))
    rss = float(np.sum(resid ** 2))
    r2 = 1.0 - rss / tss if tss > 0 else None
    adj_r2 = 1.0 - (1.0 - r2) * (n - 1) / (n - k) if (r2 is not None and n > k) else None

    # HC1 robust covariance
    scale_hc1 = n / (n - k)
    meat_hc1 = X.T @ ((resid[:, None] ** 2) * X)
    cov_hc1 = scale_hc1 * (XtX_inv @ meat_hc1 @ XtX_inv)
    se_hc1 = np.sqrt(np.maximum(np.diag(cov_hc1), 0.0))

    # Date-clustered CR1 covariance
    by_day = collections.defaultdict(list)
    for i, d in enumerate(dates):
        by_day[d].append(i)
    days = sorted(by_day)
    G = len(days)
    se_cr1 = None
    if G >= 2:
        meat_cr = np.zeros((k, k))
        for d in days:
            idx = by_day[d]
            u = X[idx].T @ resid[idx]
            meat_cr += np.outer(u, u)
        scale_cr = (G / (G - 1)) * ((n - 1) / (n - k))
        cov_cr = scale_cr * (XtX_inv @ meat_cr @ XtX_inv)
        se_cr1 = np.sqrt(np.maximum(np.diag(cov_cr), 0.0))

    # Date-clustered pairs bootstrap 90% CI
    ci90_date = {c: None for c in col_names}
    boot_valid = 0
    if G >= 2:
        rng = random.Random(seed)
        draws = {c: [] for c in col_names}
        for _ in range(b_iters):
            pick = [rng.choice(days) for _ in range(G)]
            idx = [i for d in pick for i in by_day[d]]
            Xb = X[idx]
            yb = y[idx]
            if np.linalg.matrix_rank(Xb) < k:
                continue
            try:
                bb = np.linalg.lstsq(Xb, yb, rcond=None)[0]
            except Exception:
                continue
            boot_valid += 1
            for j, c in enumerate(col_names):
                draws[c].append(float(bb[j]))
        if boot_valid >= 100:
            for c in col_names:
                arr = sorted(draws[c])
                ci90_date[c] = [round(arr[int(0.05 * len(arr))], 4), round(arr[int(0.95 * len(arr)) - 1], 4)]

    # Row-level bootstrap 90% CI (useful reference when G == 2)
    rng_r = random.Random(seed + 1000)
    r_draws = {c: [] for c in col_names}
    for _ in range(b_iters):
        idx = [rng_r.randrange(n) for _ in range(n)]
        Xb = X[idx]
        yb = y[idx]
        if np.linalg.matrix_rank(Xb) < k:
            continue
        bb = np.linalg.lstsq(Xb, yb, rcond=None)[0]
        for j, c in enumerate(col_names):
            r_draws[c].append(float(bb[j]))
    ci90_row = {}
    for c in col_names:
        arr = sorted(r_draws[c])
        ci90_row[c] = [round(arr[int(0.05 * len(arr))], 4), round(arr[int(0.95 * len(arr)) - 1], 4)] if len(arr) >= 100 else None

    coefs = {}
    for j, c in enumerate(col_names):
        b = float(beta[j])
        coefs[c] = dict(
            coef=round(b, 5),
            se_hc1=round(float(se_hc1[j]), 5),
            t_hc1=round(b / float(se_hc1[j]), 3) if se_hc1[j] > 0 else None,
            se_cr1=round(float(se_cr1[j]), 5) if se_cr1 is not None else None,
            t_cr1=round(b / float(se_cr1[j]), 3) if (se_cr1 is not None and se_cr1[j] > 0) else None,
            ci90_date_boot=ci90_date[c],
            ci90_row_boot=ci90_row[c],
        )

    return dict(
        n=n,
        k=k,
        n_days=G,
        date_min=days[0],
        date_max=days[-1],
        r2=round(r2, 4) if r2 is not None else None,
        adj_r2=round(adj_r2, 4) if adj_r2 is not None else None,
        rss=round(rss, 5),
        boot_valid_draws=boot_valid,
        date_cluster_caveat=(f'Only {G} PT date clusters; date-clustered SE/bootstrap is degenerate/coarse' if G < 5 else None),
        coefs=coefs,
    )


def run_spec(rows, features, name):
    y = [r['pct_of_posted'] for r in rows]
    dates = [r['date_pt'] for r in rows]
    col_names = ['intercept'] + features
    X = []
    for r in rows:
        row_x = [1.0]
        for f in features:
            if f == 'ln_posted_mult':
                row_x.append(math.log(r['posted_mult']))
            elif f == 'cliff_500':
                row_x.append(1.0 if r['posted_mult'] >= 500.0 else 0.0)
            elif f == 'is_live':
                row_x.append(1.0 if r['is_live'] else 0.0)
            else:
                row_x.append(float(r[f]))
        X.append(row_x)
    res = ols_fit(y, X, col_names, dates)
    res['spec'] = name
    return res


def v371a_analysis(d17_lad, pregame_rows):
    """Compare expected payout per $1 of one 1000x ticket vs two sequential rollover tickets
    (and two parallel $0.50 tickets) across the 500x+ haircut cliff."""
    h_1000 = next(r['pct_of_posted'] for r in d17_lad if r['tag'] == 'D17_LAD_1000')
    h_500 = next(r['pct_of_posted'] for r in d17_lad if r['tag'] == 'D17_LAD_500')
    h_25 = next(r['pct_of_posted'] for r in d17_lad if r['tag'] == 'D17_LAD_25')
    h_50 = next(r['pct_of_posted'] for r in d17_lad if r['tag'] == 'D17_LAD_50')
    h_100 = next(r['pct_of_posted'] for r in d17_lad if r['tag'] == 'D17_LAD_100')
    h_250 = next(r['pct_of_posted'] for r in d17_lad if r['tag'] == 'D17_LAD_250')
    h_lad_mid_mean = float(np.mean([h_25, h_50, h_100, h_250]))

    # Empirical pre-game means from full dataset
    pg_30_100 = [r['pct_of_posted'] for r in pregame_rows if 25 <= r['posted_mult'] <= 150]
    pg_ge_500 = [r['pct_of_posted'] for r in pregame_rows if r['posted_mult'] >= 500]
    pg_ge_1000 = [r['pct_of_posted'] for r in pregame_rows if r['posted_mult'] >= 1000]

    # Calibrate K=20 legs for M=1000 -> per-leg ask a = 1000^(-1/20) = 0.70795
    # Two sequential ~31.62x rollover tickets use K/2 = 10 legs each (same total K=20 legs).
    # Also check K=21 (matching D17_LAD_1000's 21 legs, posted_mult=2559.9 -> a=0.688)
    K = 20
    M = 1000.0
    a = M ** (-1.0 / K)  # 0.707946

    scenarios = [
        ('D17_LAD_25_rollover (h=0.8705 vs 0.5215)', h_25, h_1000),
        ('D17_LAD_50_rollover (h=0.7657 vs 0.5215)', h_50, h_1000),
        ('D17_LAD_25_250_mean_rollover (h=0.8116 vs 0.5215)', h_lad_mid_mean, h_1000),
        ('All_pregame_25_150_vs_ge1000', float(np.mean(pg_30_100)), float(np.mean(pg_ge_1000))),
    ]

    deltas = [-0.02, -0.01, 0.0, 0.01, 0.02]
    table = []
    for label, h_mid, h_big in scenarios:
        rows_sc = []
        for d in deltas:
            p = a + d
            ratio_k = (p / a) ** K
            ratio_half = (p / a) ** (K / 2)
            ev_one_1000x = h_big * ratio_k
            ev_two_rollover = (h_mid ** 2) * ratio_k
            ev_two_parallel_31x = h_mid * ratio_half  # $0.50 on each of two 31.6x tickets -> same E[payout/$1] as one 31.6x
            rows_sc.append(dict(
                delta_per_leg=d,
                ev_one_1000x=round(ev_one_1000x, 4),
                ev_two_rollover_31x=round(ev_two_rollover, 4),
                rollover_over_1000x_ratio=round(ev_two_rollover / ev_one_1000x, 4),
                ev_two_parallel_31x=round(ev_two_parallel_31x, 4),
            ))
        table.append(dict(
            scenario=label,
            h_mid=round(h_mid, 4),
            h_mid_sq=round(h_mid ** 2, 4),
            h_big=round(h_big, 4),
            haircut_advantage_ratio=round((h_mid ** 2) / h_big, 4),
            per_edge_ev=rows_sc,
        ))

    return dict(
        calibrated_K=K,
        calibrated_M=M,
        calibrated_leg_ask=round(a, 5),
        d17_lad_haircuts=dict(h_25=round(h_25, 4), h_50=round(h_50, 4), h_100=round(h_100, 4),
                              h_250=round(h_250, 4), h_500=round(h_500, 4), h_1000=round(h_1000, 4),
                              mean_25_250=round(h_lad_mid_mean, 4)),
        empirical_pregame_means=dict(
            n_25_150=len(pg_30_100), mean_25_150=round(float(np.mean(pg_30_100)), 4),
            n_ge_500=len(pg_ge_500), mean_ge_500=round(float(np.mean(pg_ge_500)), 4),
            n_ge_1000=len(pg_ge_1000), mean_ge_1000=round(float(np.mean(pg_ge_1000)), 4),
        ),
        architecture_note=(
            'Splitting one 1000x ticket into two sequential ~31.6x rollover tickets improves expected payout '
            'by h_mid^2 / h_1000 (+12% to +45% on D17_LAD haircuts), purely via RFQ haircut reduction. '
            'It does NOT create positive EV on fair or negative-vig legs (EV remains < 1.0 unless per-leg edge > ~+1.4% to +2.0%).'
        ),
        scenarios=table,
    )


def main():
    raw_rows = [json.loads(l) for l in open(SRC) if l.strip()]

    # Verify quotes_seen and chosen_quote_age_s counts across entire file
    all_qs_n = sum(1 for r in raw_rows if r.get('quotes_seen') is not None)
    all_qa_n = sum(1 for r in raw_rows if r.get('chosen_quote_age_s') is not None)
    qa_no_pct = [dict(tag=r.get('tag'), event=r.get('event'), chosen_quote_age_s=r.get('chosen_quote_age_s'))
                 for r in raw_rows if r.get('chosen_quote_age_s') is not None and r.get('pct_of_posted') is None]

    # Collect all placement auctions with pct_of_posted
    auctions = []
    for i, r in enumerate(raw_rows, 1):
        if r.get('row_type') == 'leg_grades' or r.get('event') in ('settlement', 'close'):
            continue
        if r.get('pct_of_posted') is None or r.get('posted_mult') is None:
            continue
        nl = r.get('n_legs')
        if nl is None:
            nl = len(r.get('legs') or [])
        if not nl or r['posted_mult'] <= 0:
            continue
        d = ptime(r)[:10]
        tk_val = r.get('ticker') or r.get('market_ticker') or r.get('mve') or f'line_{i}'
        auctions.append(dict(
            line=i,
            ticker=tk_val,
            tag=str(r.get('tag') or r.get('ticket_id') or ''),
            date_pt=d,
            placed_pt=ptime(r),
            pct_of_posted=float(r['pct_of_posted']),
            posted_mult=float(r['posted_mult']),
            n_legs=int(nl),
            quotes_seen=float(r['quotes_seen']) if r.get('quotes_seen') is not None else None,
            chosen_quote_age_s=float(r['chosen_quote_age_s']) if r.get('chosen_quote_age_s') is not None else None,
            is_live=is_live(r),
        ))

    d17_lad = [r for r in auctions if r['tag'].startswith('D17_LAD_')]

    # Deduplicated unique tickers (first auction per ticker, excluding 3 _TOPUP rows)
    seen_tk = set()
    uniq_auctions = []
    for r in auctions:
        if r['ticker'] not in seen_tk:
            seen_tk.add(r['ticker'])
            uniq_auctions.append(r)

    pregame = [r for r in auctions if not r['is_live']]
    pregame_no_extreme = [r for r in pregame if r['posted_mult'] < 10000]  # excl GB1650 (41,196x)
    sub_qa = [r for r in auctions if r['quotes_seen'] is not None and r['chosen_quote_age_s'] is not None]
    sub_qa_pregame = [r for r in sub_qa if not r['is_live']]

    # Bin summary of pct_of_posted by posted_mult
    bins = [('<25x', 0, 25), ('25-100x', 25, 100), ('100-250x', 100, 250),
            ('250-500x', 250, 500), ('500-1000x', 500, 1000), ('1000x+', 1000, float('inf'))]
    bin_summary = []
    for label, lo, hi in bins:
        sub = [r for r in auctions if lo <= r['posted_mult'] < hi]
        sub_pg = [r for r in pregame if lo <= r['posted_mult'] < hi]
        bin_summary.append(dict(
            bin=label,
            all_n=len(sub),
            all_mean_pct=round(float(np.mean([r['pct_of_posted'] for r in sub])), 4) if sub else None,
            all_median_pct=round(float(np.median([r['pct_of_posted'] for r in sub])), 4) if sub else None,
            pregame_n=len(sub_pg),
            pregame_mean_pct=round(float(np.mean([r['pct_of_posted'] for r in sub_pg])), 4) if sub_pg else None,
            pregame_median_pct=round(float(np.median([r['pct_of_posted'] for r in sub_pg])), 4) if sub_pg else None,
        ))

    regs = dict(
        full_n82_with_cliff=run_spec(auctions, ['ln_posted_mult', 'n_legs', 'cliff_500'], 'full_n82: ln_posted_mult + n_legs + cliff_500'),
        full_n82_no_cliff=run_spec(auctions, ['ln_posted_mult', 'n_legs'], 'full_n82: ln_posted_mult + n_legs'),
        full_n82_with_live_ctrl=run_spec(auctions, ['ln_posted_mult', 'n_legs', 'cliff_500', 'is_live'], 'full_n82: ln_posted_mult + n_legs + cliff_500 + is_live'),
        uniq_n79_with_cliff=run_spec(uniq_auctions, ['ln_posted_mult', 'n_legs', 'cliff_500'], 'uniq_n79: ln_posted_mult + n_legs + cliff_500'),
        pregame_only_with_cliff=run_spec(pregame, ['ln_posted_mult', 'n_legs', 'cliff_500'], 'pregame_only: ln_posted_mult + n_legs + cliff_500'),
        pregame_no_extreme_with_cliff=run_spec(pregame_no_extreme, ['ln_posted_mult', 'n_legs', 'cliff_500'], 'pregame_lt10000x: ln_posted_mult + n_legs + cliff_500'),
        sub_quotes_age_n27_full=run_spec(sub_qa, ['ln_posted_mult', 'n_legs', 'quotes_seen', 'chosen_quote_age_s', 'cliff_500'], 'sub_n27: ln_posted_mult + n_legs + quotes_seen + quote_age + cliff_500'),
        sub_quotes_age_n27_with_live=run_spec(sub_qa, ['ln_posted_mult', 'n_legs', 'quotes_seen', 'chosen_quote_age_s', 'cliff_500', 'is_live'], 'sub_n27: + is_live'),
        sub_quotes_age_pregame=run_spec(sub_qa_pregame, ['ln_posted_mult', 'n_legs', 'quotes_seen', 'chosen_quote_age_s', 'cliff_500'], 'sub_pregame: ln_posted_mult + n_legs + quotes_seen + quote_age + cliff_500'),
    )

    out = dict(
        exp=306,
        idea='IDEA-371 + V-371a',
        generated_pt=pt_now(),
        source='data/real_kalshi_combos.jsonl (read-only)',
        sample_meta=dict(
            n_auctions=len(auctions),
            n_unique_tickers=len(uniq_auctions),
            n_pregame=len(pregame),
            n_live=len(auctions) - len(pregame),
            n_barred_nov28_29=sum(1 for r in auctions if r['date_pt'] in BARRED),
            date_min=min(r['date_pt'] for r in auctions),
            date_max=max(r['date_pt'] for r in auctions),
            n_days=len({r['date_pt'] for r in auctions}),
            all_jsonl_quotes_seen_nonnull=all_qs_n,
            all_jsonl_quote_age_nonnull=all_qa_n,
            quote_age_without_pct_of_posted=qa_no_pct,
            sub_qa_n=len(sub_qa),
            sub_qa_pregame_n=len(sub_qa_pregame),
        ),
        d17_lad_verification=[dict(tag=r['tag'], n_legs=r['n_legs'], posted_mult=round(r['posted_mult'], 2),
                                   pct_of_posted=round(r['pct_of_posted'], 4), quotes_seen=r['quotes_seen'],
                                   chosen_quote_age_s=r['chosen_quote_age_s']) for r in d17_lad],
        posted_mult_bins=bin_summary,
        regressions=regs,
        v371a=v371a_analysis(d17_lad, pregame),
    )

    json.dump(out, open(OUT, 'w'), indent=1, default=str)
    print(json.dumps(dict(
        sample_meta=out['sample_meta'],
        d17_lad=out['d17_lad_verification'],
        bins=bin_summary,
        key_regs={k: dict(n=v['n'], n_days=v['n_days'], r2=v['r2'], adj_r2=v['adj_r2'], coefs=v['coefs'])
                  for k, v in regs.items()},
        v371a=out['v371a'],
    ), indent=1, default=str))
    return 0


if __name__ == '__main__':
    sys.exit(main())
