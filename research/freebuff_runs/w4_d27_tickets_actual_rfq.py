#!/usr/bin/env python3
"""W4-D27 actual RFQ combo fill comparison (real prices, separately labelled from estimates).
Reads derived JSONL/parquet/CSV only; no DB. Writes compact JSON only.
"""
import json, numpy as np, pandas as pd
from pathlib import Path

ROOT = Path('/workspace/master-betting')
RUNS = ROOT / 'research/freebuff_runs'
WORK = RUNS / 'w4_d27_tickets_work'
B19 = ROOT / 'research/runpod_gpu/batch19_build/data'
CUTOFF = '2026-12-26'

def max_drawdown(pnl, dates):
    if len(pnl) == 0:
        return 0.0
    order = np.argsort(np.asarray(dates), kind='stable')
    cum = np.cumsum(np.asarray(pnl, float)[order])
    peaks = np.maximum.accumulate(np.concatenate([[0.0], cum]))[1:]
    return float((peaks - cum).max())

def summarize(g, label):
    if len(g) == 0:
        return None
    h = g[g['all_hit'].notna()].copy()
    out = {
        'bin': label, 'n': int(len(g)), 'n_outcome_known': int(len(h)),
        'n_dates': int(g['slate_date'].nunique()),
        'median_legs': float(g['n_legs'].median()),
        'median_fill_fair_allin': float(g['fill_fair_allin'].median()),
        'mean_fill_fair_allin': float(g['fill_fair_allin'].mean()),
        'median_haircut_allin': float(1 - g['fill_fair_allin'].median()),
        'median_fill_fair_gross': float(g['fill_fair_gross'].median()),
        'median_allin_mult': float(g['allin_mult'].mean()),
    }
    if len(h):
        hit = h['all_hit'].astype(float).values
        M = h['allin_mult'].astype(float).values
        roi = hit * M - 1.0                      # per $1 staked, actual all-in fill
        pnl = 2.50 * roi
        out.update({
            'hit_rate': float(hit.mean()),
            'roi_actual_allin': float(roi.mean()),
            'pnl_per_ticket_250': float(pnl.mean()),
            'total_pnl_250': float(pnl.sum()),
            'max_drawdown_250': max_drawdown(pnl, h['slate_date'].values),
            'staked_250': float(2.50 * len(h)),
        })
    else:
        out.update({'hit_rate': None, 'roi_actual_allin': None, 'pnl_per_ticket_250': None,
                    'total_pnl_250': None, 'max_drawdown_250': None, 'staked_250': None})
    return out

def main():
    rfq = pd.read_parquet(WORK / 'actual_rfq.parquet')
    rfq = rfq[rfq['slate_date'].astype(str) <= CUTOFF].copy()
    print('actual RFQ usable rows', len(rfq), 'dates', rfq.slate_date.min(), rfq.slate_date.max(),
          'n_dates', rfq.slate_date.nunique())
    bins = [1, 2, 3, 5, 8, 12, 19, 29, 39, 49, 200]
    rfq['legs_bin'] = pd.cut(rfq['n_legs'], bins)
    rows = []
    for b, g in rfq.groupby('legs_bin', observed=True):
        rows.append(summarize(g, str(b)))
    for k in [2, 3, 5, 8, 12, 16]:
        g = rfq[rfq['n_legs'] == k]
        if len(g):
            rows.append(summarize(g, f'exact_k={k}'))
    # combined small 3/5/8/12 exact
    small = rfq[rfq['n_legs'].isin([3, 5, 8, 12])]
    if len(small):
        rows.append(summarize(small, 'exact_small_3_5_8_12'))

    # cross-check using real_ticket_legs_export per-leg fill_price
    t = pd.read_csv(B19 / 'real_ticket_legs_export.csv')
    t['dc'] = t['market_or_ticker'].astype(str).str.extract(r'-(\d{2}[A-Z]{3}\d{2})')[0]
    tk = t.groupby('ticket_id').agg(
        n=('leg_index', 'size'),
        all_hit=('leg_result', lambda s: int((s == 'hit').all()) if set(s) <= {'hit', 'miss'} else np.nan),
        prod_fill=('fill_price', lambda s: np.prod(pd.to_numeric(s, errors='coerce')) if pd.to_numeric(s, errors='coerce').notna().all() else np.nan),
        slate_date=('dc', 'first'),
        fill_n=('fill_price', 'count'),
    )
    fills = [json.loads(l) for l in open(ROOT / 'data/real_kalshi_combos.jsonl')]
    fd = {}
    for r in fills:
        if r.get('market_ticker') and r.get('stake') and r.get('max_payout') and r['market_ticker'] not in fd:
            fd[r['market_ticker']] = r
    chk = []
    for tid, row in tk.iterrows():
        dc = str(row['slate_date']) if pd.notna(row['slate_date']) else ''
        try:
            iso = pd.to_datetime(dc, format='%y%b%d').date().isoformat() if dc else ''
        except Exception:
            iso = ''
        if tid in fd and pd.notna(row['prod_fill']) and iso and iso <= CUTOFF:
            r = fd[tid]
            if r['stake'] <= 0 or row['prod_fill'] <= 0:
                continue
            allin_mult = float(r['max_payout']) / float(r['stake'])
            chk.append(dict(ticket_id=tid, n_legs=int(row['n']), slate_date=iso,
                            all_hit=row['all_hit'], prod_fill=float(row['prod_fill']),
                            allin_mult=allin_mult, fill_fair_allin=allin_mult * float(row['prod_fill'])))
    chk = pd.DataFrame(chk)
    # compare on matched subset of actual_rfq
    side_check = None
    if len(chk):
        m = rfq.merge(chk[['ticket_id', 'n_legs', 'fill_fair_allin']], left_on='ticker', right_on='ticket_id', suffixes=('_sideask', '_legfill'))
        side_check = {
            'n_matched_fillprice': int(len(chk)),
            'n_both_prices': int(len(m)),
            'median_fill_fair_legfill': float(chk['fill_fair_allin'].median()),
            'median_fill_fair_sideask': float(rfq['fill_fair_allin'].median()),
            'median_legs_legfill': float(chk['n_legs'].median()),
        }
        if len(m):
            side_check['both_median_sideask'] = float(m['fill_fair_allin_sideask'].median())
            side_check['both_median_legfill'] = float(m['fill_fair_allin_legfill'].median())
            side_check['both_corr'] = float(m['fill_fair_allin_sideask'].corr(m['fill_fair_allin_legfill']))

    # actual fill/fair vs disc002 curve reference
    out = {
        'source': 'data/real_kalshi_combos.jsonl actual stake/cost/max_payout joined to '
                  'research/runpod_gpu/batch19_build/data/kalshi_combo_legs.parquet leg side_ask; '
                  'cross-check real_ticket_legs_export.csv fill_price',
        'note': 'Actual Kalshi RFQ combo fills; prices are actual all-in fills, not estimates. '
                'Small 3/5/8/12-leg sample is tiny; most actual combos have 10-50+ legs.',
        'n_unique_fill_tickers': int(len(fd)),
        'n_usable_matched_complete_legasks': int(len(rfq)),
        'date_min': str(rfq['slate_date'].min()), 'date_max': str(rfq['slate_date'].max()),
        'n_dates': int(rfq['slate_date'].nunique()),
        'disc002_test_2_19_median_fill_fair_allin': 0.8616319725204,
        'disc002_test_20_29_median_fill_fair_allin': 0.5800750885249855,
        'rows': rows,
        'fillprice_crosscheck': side_check,
    }
    json.dump(out, open(WORK / 'actual_rfq_summary.json', 'w'), default=str, indent=1)
    print(json.dumps(out, default=str, indent=1)[:5000])
    print('\nleg-count bins:')
    for r in rows:
        print({k: (round(v, 4) if isinstance(v, float) else v) for k, v in r.items() if k in
               ['bin', 'n', 'median_legs', 'median_fill_fair_allin', 'median_haircut_allin', 'hit_rate', 'roi_actual_allin', 'pnl_per_ticket_250']})

if __name__ == '__main__':
    main()
