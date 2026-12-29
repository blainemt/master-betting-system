#!/usr/bin/env python3
"""MA-01: Period-market (1Q/1H/quarters, NHL periods) 85-97c high-price
leg calibration & fee-adjusted ROI scan on real Kalshi pregame asks.

Untested high-leverage idea tested:
  "1Q/1H period high-price legs (totals, 1H team totals, quarter totals),
   85-97c YES/NO, across NBA and NHL, walk-forward real asks + exact fees."

Research only. Read-only inputs. No bets / APIs / live wiring.
Artifacts: ma01_period_high_price_scan.json / .md inside research/freebuff_runs/.
"""
import os, sys, json, tempfile, datetime
import numpy as np
import pandas as pd
from scipy import stats

HERE = os.path.dirname(os.path.abspath(__file__))
FB = os.path.dirname(HERE)
ROOT = os.path.dirname(os.path.dirname(FB))
sys.path.insert(0, HERE)
sys.path.insert(0, FB)
from period_loader import load_period_panel, kalshi_fee_1
import frozen_evaluator as fe

STUDY = 'MA-01'
OUT_JSON = os.path.join(FB, 'ma01_period_high_price_scan.json')
OUT_MD = os.path.join(FB, 'ma01_period_high_price_scan.md')
TMP_DIR = os.path.join(HERE, 'tmp_ma01')
os.makedirs(TMP_DIR, exist_ok=True)


def agg_metrics(sub):
    if len(sub) == 0:
        return None
    y = sub['y'].values.astype(float)
    p = sub['price'].values.astype(float)
    f1 = kalshi_fee_1(p)
    post = (y - p - f1) / p
    cap = (p + f1) / p
    n = int(len(sub))
    roi = float(post.sum() / cap.sum())
    # date-cluster t on per-date aggregate ROI
    d = sub.assign(_post=post, _cap=cap).groupby('et_date').agg(post=('_post', 'sum'), cap=('_cap', 'sum'))
    droi = (d['post'] / d['cap']).values
    D = int(len(droi))
    if D >= 2 and np.std(droi, ddof=1) > 0:
        t = float(np.mean(droi) / (np.std(droi, ddof=1) / np.sqrt(D)))
        pval = float(stats.t.sf(t, df=D - 1))
    else:
        t, pval = 0.0, 1.0
    return dict(n=n, dates=int(sub['et_date'].nunique()), games=int(sub['game_key'].nunique()),
                mean_price=float(p.mean()), mean_fee=float(f1.mean()), hit=float(y.mean()),
                hit_minus_price_pp=float((y.mean() - p.mean()) * 100.0),
                roi_post_fee=roi, cluster_t_date=t, p_one_sided=pval,
                brier=float(np.mean((p - y) ** 2)))


def main():
    t0 = datetime.datetime.now(datetime.timezone.utc)
    df = load_period_panel()
    coverage = dict(raw_rows=int(len(df)), raw_dates=int(df['et_date'].nunique()),
                    date_min=str(df['et_date'].min()), date_max=str(df['et_date'].max()),
                    raw_events=int(df['event'].nunique()))
    # primary execution filter: real bids/asks, spread <= 5c (same as W1/W6)
    df = df[df['spread'] <= 0.05].copy()

    # build YES and NO side rows in the target price bands
    frames = []
    for side, price, y in [('YES', df['ask'].values, df['y'].values),
                           ('NO', 1.0 - df['bid'].values, 1 - df['y'].values)]:
        tmp = df.copy()
        tmp['side'] = side
        tmp['price'] = price
        tmp['y'] = y
        frames.append(tmp)
    legs = pd.concat(frames, ignore_index=True)
    legs = legs[(legs['price'] > 0) & (legs['price'] < 1)].copy()
    legs['band'] = np.where((legs['price'] >= 0.85) & (legs['price'] < 0.90), '85-90',
                    np.where((legs['price'] >= 0.90) & (legs['price'] < 0.95), '90-95',
                    np.where((legs['price'] >= 0.95) & (legs['price'] < 0.97), '95-97', 'other')))
    legs = legs[legs['band'] != 'other'].copy()
    coverage['band_rows_pre_primary_filter'] = int(len(legs))
    coverage['band_rows_spread_le_5c'] = int(len(legs))
    coverage['dates_in_bands'] = int(legs['et_date'].nunique())

    dates = sorted(legs['et_date'].unique())
    split_idx = len(dates) // 2  # predeclared fixed chronological halves
    split_date = dates[split_idx - 1]
    legs['split'] = np.where(legs['et_date'] <= split_date, 'train', 'test')
    coverage.update(dates_total=len(dates), split_date=split_date,
                    train_dates=int(legs.loc[legs['split'] == 'train', 'et_date'].nunique()),
                    test_dates=int(legs.loc[legs['split'] == 'test', 'et_date'].nunique()))

    # predeclared formal variant families:
    #  F_a: sport x period x mtype x band x side (bands 85-95) with n>=50, dates>=5
    #  F_b: pooled sport x mtype x band x side (85-95) with n>=50, dates>=5
    legs_prim = legs[legs['band'].isin(['85-90', '90-95'])].copy()
    variants = []
    for fam_name, keys in [('cell', ['sport', 'period', 'mtype', 'band', 'side']),
                           ('pooled', ['sport', 'mtype', 'band', 'side'])]:
        for gval, g in legs_prim.groupby(keys, dropna=False):
            if not isinstance(gval, tuple):
                gval = (gval,)
            name = f"{fam_name}|" + '|'.join(str(x) for x in gval)
            if len(g) < 50 or g['et_date'].nunique() < 5:
                continue
            variants.append((name, fam_name, keys, g))

    results = []
    for name, fam_name, keys, g in variants:
        full = agg_metrics(g)
        tr = agg_metrics(g[g['split'] == 'train'])
        te = agg_metrics(g[g['split'] == 'test'])
        # frozen evaluator canonical eval + append-only ledger row
        tmp_csv = os.path.join(TMP_DIR, 'tmp.csv')
        g[['et_date', 'y', 'price', 'game_key']].rename(columns={'et_date': 'date', 'y': 'outcome'}).to_csv(tmp_csv, index=False)
        try:
            m, row = fe.log_evaluation(tmp_csv, STUDY, name, status='discard',
                                       family=f'period_high_price_{fam_name}', write_log=True,
                                       B=300, note='period high-price calibration scan')
            fe_roi = m.get('roi_post_fee'); fe_ci = m.get('roi_post_fee_boot95_cluster')
        except Exception as e:
            fe_roi, fe_ci = None, None
        rec = dict(variant=name, family=fam_name, keys=list(keys),
                   **{f'full_{k}': v for k, v in full.items()},
                   train_roi=tr['roi_post_fee'] if tr else None,
                   test_roi=te['roi_post_fee'] if te else None,
                   test_n=te['n'] if te else 0,
                   train_n=tr['n'] if tr else 0,
                   fe_roi_post_fee=fe_roi, fe_ci_cluster=fe_ci)
        results.append(rec)

    # BH over formal primary variants (85-95c)
    pvals = [r['full_p_one_sided'] for r in results]
    qs = fe.benjamini_hochberg(pvals)
    for r, q in zip(results, qs):
        r['bh_q'] = q
        r['certified_winner'] = bool(
            q is not None and q <= 0.05 and r['full_n'] >= 50 and r['full_dates'] >= 5
            and r['full_roi_post_fee'] > 0 and (r['train_roi'] or -1) > 0 and (r['test_roi'] or -1) > 0
            and r['full_cluster_t_date'] >= 3.0)
    results.sort(key=lambda r: r['full_roi_post_fee'], reverse=True)

    # sensitivity band 95-97c (not part of primary BH family; descriptive only)
    sens = []
    legs_sens = legs[legs['band'] == '95-97']
    for gval, g in legs_sens.groupby(['sport', 'period', 'mtype', 'side'], dropna=False):
        if len(g) < 50 or g['et_date'].nunique() < 5:
            continue
        m = agg_metrics(g)
        sens.append(dict(cell='|'.join(map(str, gval)), **m))
    sens.sort(key=lambda r: r['roi_post_fee'], reverse=True)

    positive_train_test = [r for r in results if r['full_roi_post_fee'] > 0 and (r['train_roi'] or 0) > 0
                           and (r['test_roi'] or 0) > 0 and r['full_n'] >= 50 and r['full_dates'] >= 5]
    verdict = 'NO EDGE'
    if any(r['certified_winner'] for r in results):
        verdict = 'CANDIDATE EDGE: BH-certified cell; needs forward shadow'
    out = dict(study=STUDY, generated_utc=t0.isoformat(),
               title='Period-market 85-97c high-price calibration & fee-adjusted ROI scan',
               verdict=verdict, edge=bool(any(r['certified_winner'] for r in results)),
               deployable_fix=False,
               guardrails=dict(
                   source='research/strategy_lab/leg_selection_grid_data/periods/snapshots.json + mk_*.json',
                   quote_timing='pre-tip top-of-book quotes (lag 120-300 min), no sizes',
                   real_ask_only=True, synthetic_ask_used=False,
                   fee='exact taker ceil(0.07*p*(1-p)*100)/100 per 1 contract',
                   et_date_source='close_time UTC -> America/New_York (fallback ticker date token)',
                   max_date='2026-12-26', excluded_dates=['2026-11-28', '2026-11-29'],
                   spread_filter='bid-ask <= 0.05',
                   split=f'chronological: train dates <= {split_date}, test later dates',
                   maker_claim=False,
                   caveat='single 2026-27 season; period quotes at T-2h with no depth; closing/season concentration',
               ),
               coverage=coverage,
               n_formal_variants=len(results),
               bh_certified_winners=int(sum(1 for r in results if r['certified_winner'])),
               positive_train_and_test_cells=len(positive_train_test),
               best_cells=results[:15],
               all_variants=results,
               sensitivity_95_97c=sens[:15])
    with open(OUT_JSON, 'w') as fh:
        json.dump(out, fh, indent=2, default=str)

    # markdown report
    L = []
    L.append('# MA-01 — Period-market 85–97c high-price leg calibration & ROI scan\n')
    L.append(f"**Verdict: {verdict}** (EDGE={out['edge']}, DEPLOYABLE_FIX=False; research only, no bets/live wiring).\n")
    L.append(f"Generated: {out['generated_utc']}\n")
    L.append('## 1. What was tested\n')
    L.append('Untested high-leverage idea: high-price (85–97c) **1Q / 1H / quarter / NHL period** legs on real Kalshi pregame quotes — including 1H team totals (`KXNBA1HTEAMTOTAL`) and quarter/half totals, which prior 1Q/1H studies did not scan as a real-ask high-price calibration family. Both YES (ask) and NO (1 − bid) sides are tested, with exact Kalshi taker fees and a chronological split.\n')
    L.append('## 2. Data audit & guardrails\n')
    L.append(f"- Real Kalshi period snapshots: {coverage['raw_rows']:,} tickers, {coverage['raw_dates']} ET dates ({coverage['date_min']}..{coverage['date_max']}), {coverage['raw_events']:,} events. Quotes are pre-tip top-of-book (lag 120–300 min), **no sizes**.\n")
    L.append(f"- After spread ≤ 5c filter and bands 85–97c: {coverage['band_rows_spread_le_5c']:,} side-legs across {coverage['dates_in_bands']} ET dates.\n")
    L.append(f"- Split: train dates ≤ {split_date} ({coverage['train_dates']} dates), test later dates ({coverage['test_dates']} dates).\n")
    L.append('- ET `slate_date` comes from `close_time` UTC converted to America/New_York (ticker date token as fallback); dates > 2026-12-26 and Nov 28–29 excluded.\n')
    L.append('- Real asks only; no `translated_main_fair` / zero-vig synthetic asks. Taker fee = `ceil(0.07·p·(1−p)·100)/100`. No maker claim (no fill data).\n')
    L.append(f"- Formal variants: {len(results)} (sport×period×mtype×band×side and pooled sport×mtype×band×side, n≥50, ≥5 dates; BH over all {len(results)}).\n\n")
    L.append('## 3. Results\n')
    L.append(f"- BH q≤0.05 certified winners (also n≥50, ≥5 dates, positive full/train/test, date cluster t≥3.0): **{out['bh_certified_winners']}**.\n")
    L.append(f"- Cells with positive full, train and test ROI: **{len(positive_train_test)}** of {len(results)}.\n")
    L.append('\n### Top 15 formal variants (85–95c)\n')
    L.append('| variant | n | dates | price | hit | hit−ask pp | ROI post-fee | cluster t | BH q | train ROI | test ROI |\n|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|\n')
    for r in results[:15]:
        L.append(f"| {r['variant']} | {r['full_n']} | {r['full_dates']} | {r['full_mean_price']:.3f} | {r['full_hit']:.4f} | {r['full_hit_minus_price_pp']:+.2f} | {r['full_roi_post_fee']*100:+.2f}% | {r['full_cluster_t_date']:.2f} | {r['bh_q']:.3g} | {(r['train_roi'] or 0)*100:+.2f}% | {(r['test_roi'] or 0)*100:+.2f}% |\n")
    L.append('\n### 95–97c sensitivity (descriptive; outside primary BH family)\n')
    L.append('| cell | n | dates | price | hit | hit−ask pp | ROI post-fee | cluster t |\n|---|---:|---:|---:|---:|---:|---:|---:|\n')
    for r in sens[:10]:
        L.append(f"| {r['cell']} | {r['n']} | {r['dates']} | {r['mean_price']:.3f} | {r['hit']:.4f} | {r['hit_minus_price_pp']:+.2f} | {r['roi_post_fee']*100:+.2f}% | {r['cluster_t_date']:.2f} |\n")
    L.append('\n## 4. Red-team notes\n')
    L.append('- Single 2026-27 season (Nov 6–Dec 26), 49 ET dates; no cross-season replication is possible because Kalshi period markets started in 2026-27.\n')
    L.append('- Quotes are at T−2h top-of-book, with no depth/size; fills at these asks are unproven for large size. No maker/liquidity claim.\n')
    L.append('- Any surviving cell would still need forward shadowing on dates after 2026-12-26 (not opened here) and a multi-look gate before promotion.\n\n')
    L.append('## 5. Files\n')
    L.append('- `research/freebuff_runs/ma01_period_high_price_scan.py` (script)\n- `research/freebuff_runs/ma01_period_high_price_scan.json` (full results)\n- `research/freebuff_runs/ma01_period_high_price_scan.md` (this report)\n')
    with open(OUT_MD, 'w') as fh:
        fh.write(''.join(L))
    print('MA-01 done', verdict, 'variants', len(results), 'winners', out['bh_certified_winners'],
          'positive_train_test', len(positive_train_test))
    for r in results[:8]:
        print(f"  {r['variant']} n={r['full_n']} d={r['full_dates']} roi={r['full_roi_post_fee']*100:+.2f}% t={r['full_cluster_t_date']:.2f} q={r['bh_q']:.3g} train={r['train_roi']*100:+.2f}% test={r['test_roi']*100:+.2f}%")


if __name__ == '__main__':
    main()
