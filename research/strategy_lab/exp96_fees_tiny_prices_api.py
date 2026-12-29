#!/usr/bin/env python3
"""Exp 96 (LARGE_PARLAY_EDGE E5 + E1/E3 on the FULL API order/fill/settlement history; SL-3 items a, c).
Read-only on research/risk/raw*/ captured Kalshi API pulls (no new API calls).  Per-MVE-ticker real fills -> realized payout/stake by fill-price bucket and date window;
taker/maker verification; fee formula exactness; price-tick / limit-vs-fill improvement."""
import os, sys, json, collections, datetime as dt, numpy as np
sys.path.insert(0, os.path.dirname(__file__)); from lpe_common import *
R = lambda p: json.load(open(os.path.join(ROOT, p)))
F = {}
for f in ['research/risk/raw_historical/hist_fills.json', 'research/risk/raw/fills.json']:
    for x in R(f): F[x['fill_id']] = x
O = {}
for f in ['research/risk/raw_historical/hist_orders.json', 'research/risk/raw/orders.json', 'research/grok_work/blaine_nfl_ml_2026-11-24/raw/orders.json']:
    for o in R(f): O[o['order_id']] = o
OUT = {}
# --- 1. taker / maker verification
mve_f = [x for x in F.values() if 'KXMVE' in x['ticker']]
OUT['taker_maker'] = dict(unique_fills=len(F), taker=sum(x['is_taker'] for x in F.values()), maker=sum(not x['is_taker'] for x in F.values()),
    mve_fills=len(mve_f), mve_taker=sum(x['is_taker'] for x in mve_f), mve_maker=sum(not x['is_taker'] for x in mve_f),
    live_portfolio_fills_file=dict(n=len(R('research/risk/raw/fills.json')), taker=sum(x['is_taker'] for x in R('research/risk/raw/fills.json')), maker=sum(not x['is_taker'] for x in R('research/risk/raw/fills.json'))),
    maker_fills_detail=[dict(ticker=x['ticker'], action=x['action'], count=x['count_fp'], fee=x['fee_cost'], created=x['created_time']) for x in F.values() if not x['is_taker']],
    unique_orders=len(O), order_status=dict(collections.Counter(o['status'] for o in O.values())),
    mve_orders=sum('KXMVE' in o['ticker'] for o in O.values()), mve_orders_status=dict(collections.Counter(o['status'] for o in O.values() if 'KXMVE' in o['ticker'])),
    mve_orders_with_maker_fill=sum(1 for o in O.values() if 'KXMVE' in o['ticker'] and (float(o['maker_fill_cost_dollars']) > 0 or float(o['maker_fees_dollars']) > 0)),
    mve_orders_with_remaining_unfilled=sum(1 for o in O.values() if 'KXMVE' in o['ticker'] and float(o['remaining_count_fp']) > 0),
    orders_date_min=min(o['created_time'] for o in O.values() if 'KXMVE' in o['ticker']), orders_date_max=max(o['created_time'] for o in O.values() if 'KXMVE' in o['ticker']))
# --- 2. fee formula exactness (taker), price grid, limit-vs-fill
err = []
for x in F.values():
    if x['is_taker']:
        p = float(x['yes_price_dollars']); c = float(x['count_fp']); err.append(float(x['fee_cost']) - 0.07 * c * p * (1 - p))
err = np.array(err)
OUT['fee_formula'] = dict(n=len(err), max_abs_err=float(np.max(np.abs(err))), mean_err=float(err.mean()), frac_abs_lt_0p0005=float(np.mean(np.abs(err) < 0.0005)),
                          note='fee_cost == 0.07*C*P*(1-P) to 6dp on fractional contracts: no cent rounding / no rounding benefit observed')
pr = np.array([float(x['yes_price_dollars']) for x in mve_f])
OUT['price_grid'] = dict(n=len(pr), frac_on_0p0001_grid=float(np.mean(np.abs(pr * 1e4 - np.round(pr * 1e4)) < 1e-6)), frac_below_1c=float(np.mean(pr < 0.01)),
                         rel_tick_at_price={str(p): round(0.0001 / p, 3) for p in (0.0007, 0.0015, 0.003, 0.005, 0.0099)}, note='ticks: 0.0001 below $0.01; 0.001 from $0.01 to $0.99 (market price_ranges)')
imp = []
for o in O.values():
    if 'KXMVE' in o['ticker'] and o['action'] == 'buy' and float(o['fill_count_fp']) > 0:
        avg = float(o['taker_fill_cost_dollars']) / float(o['fill_count_fp']); lim = float(o['yes_price_dollars'])
        imp.append((lim, avg))
imp = np.array(imp)
OUT['limit_vs_fill'] = dict(n=len(imp), frac_fill_below_limit=float(np.mean(imp[:, 1] < imp[:, 0] - 5e-5)), mean_rel_improvement=float(np.mean((imp[:, 0] - imp[:, 1]) / imp[:, 0])),
                            note='taker limit orders fill at the maker quote; no systematic price improvement' if np.mean(imp[:, 1] < imp[:, 0] - 5e-5) < 0.05 else 'price improvement present')

# fee exactness by era
era = collections.defaultdict(list)
for x in F.values():
    if x['is_taker']:
        p = float(x['yes_price_dollars']); c = float(x['count_fp']); fe = float(x['fee_cost']); e = 0.07 * c * p * (1 - p)
        era['pre_2026-06' if x['created_time'] < '2026-06-01' else '2026-06_on'].append((fe - e, fe, c * p, fe % 0.002 < 1e-9 or abs(fe / 0.002 - round(fe / 0.002)) < 1e-6))
OUT['fee_formula_by_era'] = {k: dict(n=len(v), max_abs_err=round(float(max(abs(a[0]) for a in v)), 5), mean_overage_dollars=round(float(np.mean([a[0] for a in v])), 5),
                                      total_fee=round(sum(a[1] for a in v), 2), fee_over_premium=round(sum(a[1] for a in v) / sum(a[2] for a in v), 4), frac_multiple_of_0p002=round(float(np.mean([a[3] for a in v])), 3)) for k, v in era.items()}
# --- 3. per-MVE-ticker table: buys only, no sells, settled
st = {s['ticker']: s for s in R('research/risk/raw/settlements.json')}
hp = {m['ticker']: m for m in R('research/risk/raw_historical/hist_positions.json')['market_positions']}
by = collections.defaultdict(list)
for x in mve_f: by[x['ticker']].append(x)
T = []; skipped = collections.Counter()
for t, fs in by.items():
    if any(x['action'] == 'sell' for x in fs): skipped['has_sell_cashout'] += 1; continue
    cost = sum(float(x['count_fp']) * float(x['yes_price_dollars']) for x in fs if x['side'] == 'yes'); n = sum(float(x['count_fp']) for x in fs)
    if any(x['side'] != 'yes' for x in fs): skipped['non_yes_side'] += 1; continue
    fees = sum(float(x['fee_cost']) for x in fs); day = min(x['created_time'] for x in fs)
    d_pt = (dt.datetime.fromisoformat(day.replace('Z', '+00:00')) - dt.timedelta(hours=8)).strftime('%Y-%m-%d')
    if t in st:
        won = st[t]['market_result'] == 'yes'; res = st[t]['market_result']
        if res not in ('yes', 'no'): skipped['scalar'] += 1; continue
        payout = n if won else 0.0; src = 'live_settlement'
    elif t in hp:
        pnl = float(hp[t]['realized_pnl_dollars']); tr = float(hp[t]['total_traded_dollars']); payout = pnl + tr; won = payout > 0.005; src = 'hist_position'
        if won: payout = n  # winning payout is contracts
    else: skipped['unsettled_or_unknown'] += 1; continue
    T.append(dict(ticker=t, day=d_pt, n=n, cost=cost, fees=fees, stake=cost + fees, c=(cost + fees) / n, p=cost / n, mult=n / (cost + fees), won=won, payout=payout, src=src, series=t.split('-')[0]))
OUT['table_meta'] = dict(n_tickers=len(T), wins=sum(t['won'] for t in T), skipped=dict(skipped), by_series=dict(collections.Counter(t['series'] for t in T)), by_src=dict(collections.Counter(t['src'] for t in T)))
def win(d):
    if d < '2026-10-02': return 'hist_tier_pre_oct02'
    if d < '2026-11-06': return 'oct02_nov05'
    if d <= '2026-11-20': return 'train_nov06_20'
    if '2026-11-28' <= d <= '2026-11-29': return 'barred_nov28_29'
    return 'holdout_nov21_dec01'
for t in T: t['win'] = win(t['day'])
def summ(sub, name):
    if not sub: return dict(name=name, n=0)
    S = sum(t['stake'] for t in sub); P = sum(t['payout'] for t in sub); w = sum(t['won'] for t in sub); cs = [t['c'] for t in sub]
    out = dict(name=name, n=len(sub), wins=w, stake=round(S, 2), payout=round(P, 2), ev_per_dollar=round(P / S - 1, 4),
               ev_ci95_day_cluster=[round(x, 4) for x in boot_cluster([(t['stake'], t['payout']) for t in sub], [t['day'] for t in sub], lambda s: sum(a[1] for a in s) / sum(a[0] for a in s) - 1, B=2000)],
               breakeven_expected_wins=round(sum(cs), 2), median_mult=round(float(np.median([t['mult'] for t in sub])), 1), **{k: v for k, v in holdout_line([t['day'] for t in sub], None, '').items() if k != 'label'})
    if len(sub) >= 5:
        out['lambda_upper95'] = round(pb_lambda_upper(cs, w), 3); out['ev_upper95'] = round(out['lambda_upper95'] - 1, 3)
        rng = np.random.default_rng(1); U = rng.random((20000, len(cs))); out['p_wins_le_obs_if_EV_zero'] = round(float(np.mean((U < np.array(cs)).sum(1) <= w)), 4)
    return out
OUT['ALL'] = summ(T, 'all settled buy-only MVE tickets (API history)')
for w in sorted(set(t['win'] for t in T)): OUT[f'win|{w}'] = summ([t for t in T if t['win'] == w], w)
def pbk(p): return '<2c(all-in)' if p < .02 else '2-10c' if p < .10 else '10-30c' if p < .30 else '30c+'
for b in ['<2c(all-in)', '2-10c', '10-30c', '30c+']:
    OUT[f'price_bucket|{b}|ex_barred'] = summ([t for t in T if pbk(t['c']) == b and t['win'] != 'barred_nov28_29'], b + ' ex barred')
    OUT[f'price_bucket|{b}|barred'] = summ([t for t in T if pbk(t['c']) == b and t['win'] == 'barred_nov28_29'], b + ' barred')
for lo, hi in ((0, .005), (.005, .02), (.02, .05), (.05, .2), (.2, 1.01)):
    OUT[f'price_fine|{lo}-{hi}|ex_barred'] = summ([t for t in T if lo <= t['c'] < hi and t['win'] != 'barred_nov28_29'], f'{lo}-{hi} ex barred')
OUT['mult_50_plus_ex_barred'] = summ([t for t in T if t['mult'] >= 50 and t['win'] != 'barred_nov28_29'], '>=50x ex barred')
OUT['mult_50_1000_ex_barred'] = summ([t for t in T if 50 <= t['mult'] <= 1000 and t['win'] != 'barred_nov28_29'], '50-1000x ex barred')
OUT['mult_50_plus_barred'] = summ([t for t in T if t['mult'] >= 50 and t['win'] == 'barred_nov28_29'], '>=50x barred')
for s_ in sorted(set(t['series'] for t in T)): OUT[f'series|{s_}'] = summ([t for t in T if t['series'] == s_], s_)
OUT['wins_list'] = [dict(ticker=t['ticker'], day=t['day'], mult=round(t['mult'], 2), cost=round(t['stake'], 2), series=t['series']) for t in T if t['won']]
# --- 4. exact math at tiny prices ($1 stake)
mathrows = []
for mult in (50, 100, 250, 500, 750, 1000, 1500):
    p = 1 / mult  # approx price
    for stake in (1.0, 5.0):
        C = stake / (p + 0.07 * p * (1 - p)); f = 0.07 * C * p * (1 - p)
        mathrows.append(dict(payout_mult_quote=mult, stake=stake, contracts=round(C, 2), fee=round(f, 4), fee_pct_of_premium=round(100 * f / (C * p), 2), breakeven_true_p=round((C * p + f) / C, 6), required_p_over_quote_price=round((C * p + f) / (C * p), 4)))
OUT['tiny_price_math'] = mathrows
json.dump(dict(results=OUT, table=T), open(os.path.join(os.path.dirname(__file__), 'exp96_fees_tiny_prices_results.json'), 'w'), indent=1, default=str)
for k, v in OUT.items():
    if k in ('tiny_price_math',): continue
    print(k, json.dumps(v)[:700])
