#!/usr/bin/env python3
"""Exp 133 (IDEA-2026-12-02-170): fee rounding audit at $1 stakes.  PAPER / READ-ONLY.
(Briefed as Exp 132; 132 was claimed at 4:12 PM PT by exp132_samegame_corr_check.py, so this is 133.  Seed kept at 132 as briefed.)
Data: research/risk/raw_live/fills.json + research/risk/raw_historical/hist_fills.json (dedup on fill_id -> 828 fills),
      research/risk/raw_historical/hist_orders.json (order-level taker_fees_dollars, to see accumulator rebates).
Question: do actual per-fill fee_cost values exceed the continuous 0.07*C*P*(1-P) the lab uses?
Fee models compared (P = price paid on the traded side, C = contracts):
  cont        = 0.07*C*P*(1-P)                                    (lab)
  centicent   = Kalshi docs 'Fee Rounding' (direct member): trade=ceil_6dp(cont); buy fee = ceil_4dp(C*P+trade) - C*P;
                sell fee = C*P - floor_4dp(C*P - trade)  (no accumulator rebate modelled)
  ceil_fill   = ceil to the cent per fill (old schedule / FCM accounts)
  ceil_order  = ceil to the cent of the order's summed cont (brief's 'round_up per order')
Bootstrap: resample PT calendar days of fill ('nights'), B=2000, seed 132.  Stake = C*P (position cost, excl. fee)."""
import os, json, math, numpy as np, pandas as pd
H = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(H, '..', '..'))
L = json.load(open(os.path.join(ROOT, 'research/risk/raw_live/fills.json')))
HF = json.load(open(os.path.join(ROOT, 'research/risk/raw_historical/hist_fills.json')))
O = json.load(open(os.path.join(ROOT, 'research/risk/raw_historical/hist_orders.json')))
OUT = {'exp': 133, 'idea': 'IDEA-2026-12-02-170', 'paper': True, 'n_live_raw': len(L), 'n_hist_raw': len(HF)}
df = pd.DataFrame(L + HF); OUT['n_overlap_fill_id'] = int(len(df) - df.fill_id.nunique()); df = df.drop_duplicates('fill_id').copy()
for c in ['count_fp', 'fee_cost', 'yes_price_dollars', 'no_price_dollars']: df[c] = df[c].astype(float)
df['P'] = np.where(df.side == 'yes', df.yes_price_dollars, df.no_price_dollars)
df['stake'] = df.count_fp * df.P
df['cont'] = 0.07 * df.count_fp * df.P * (1 - df.P)
eps = 1e-9
c6 = lambda x: np.ceil(np.round(x * 1e6, 6) - eps) / 1e6
c4 = lambda x: np.ceil(np.round(x * 1e4, 6) - eps) / 1e4
f4 = lambda x: np.floor(np.round(x * 1e4, 6) + eps) / 1e4
c2 = lambda x: np.ceil(np.round(x * 1e2, 6) - eps) / 1e2
tr = c6(df.cont)
df['centicent'] = np.where(df.action == 'buy', c4(df.stake + tr) - df.stake, df.stake - f4(df.stake - tr))
df['ceil_fill'] = c2(df.cont)
oc = df.groupby('order_id').cont.transform('sum'); share = df.cont / oc.replace(0, np.nan)
df['ceil_order'] = (c2(df.groupby('order_id').cont.transform('sum')) * share).fillna(0)  # order-level ceil allocated pro rata
df['t'] = pd.to_datetime(df.created_time, format='ISO8601').dt.tz_convert('America/Los_Angeles'); df['night'] = df.t.dt.date.astype(str)
df['combo'] = df.ticker.str.startswith('KXMVE')
df['frac'] = (np.round(df.count_fp * 100) % 100 != 0)
df['excess'] = df.fee_cost - df.cont
for m in ['cont', 'centicent', 'ceil_fill']: df['match_' + m] = (df.fee_cost - df[m]).abs() < 5e-7
# regime: fills whose actual fee is exactly a cent multiple and > cont
df['cent_multiple'] = (np.round(df.fee_cost * 1e6) % 10000 == 0)
od = df.groupby('order_id').agg(order_stake=('stake', 'sum'), n_fills=('fill_id', 'size'))
df = df.join(od, on='order_id')
df['stake_bucket'] = pd.cut(df.order_stake, [-1, 2, 10, 1e9], labels=['<$2', '$2-10', '>$10'])
df['price_band'] = pd.cut(df.P, [0, 0.0025, 0.01, 0.05, 0.5, 0.9, 1.0], labels=['<=.0025', '.0025-.01', '.01-.05', '.05-.50', '.50-.90', '>.90'])
# era: detect last date on which a cent-rounded fee above cont was seen
old = df[df.cent_multiple & (df.fee_cost > df.cont + 1e-6)]
switch = df[(df.t > old.t.max())].t.min() if len(old) else None
OUT['era_detection'] = dict(last_cent_rounded_fee_above_cont=str(old.t.max()), first_fill_after=str(switch),
                           rule='era OLD = fills on/before last fill whose fee is a whole-cent multiple above continuous')
df['plus1cc'] = (df.fee_cost - df.centicent - 1e-4).abs() < 5e-7
mid_end = df[df.plus1cc & (df.t > old.t.max())].t.max()
OUT['era_detection']['last_centicent_plus_0.0001_fill'] = str(mid_end)
df['era'] = np.where(df.t <= old.t.max(), 'A_old_cent_rounding', np.where(df.t <= mid_end, 'B_centicent_plus_0.0001', 'C_current_centicent'))
df['month'] = df.t.dt.strftime('%Y-%m')
OUT['exact_match_by_month'] = {m: dict(n=int(len(S)), cont=round(float(S.match_cont.mean()), 3), centicent=round(float(S.match_centicent.mean()), 3),
    centicent_plus_1cc=round(float(S.plus1cc.mean()), 3), ceil_fill=round(float(S.match_ceil_fill.mean()), 3)) for m, S in df.groupby('month')}
ALL = df; df = ALL[(ALL.action == 'buy') & ALL.is_taker].copy()   # PRIMARY: taker buys (what a ticket costs)
OUT['primary_set'] = 'taker buys; stake = C*P paid; sells (cash-outs, stake=proceeds) and maker fills reported apart'
OUT['sells'] = summ_placeholder = None
rng = np.random.default_rng(132); B = 2000

def summ(S, boot=True):
    r = dict(n_fills=int(len(S)), n_orders=int(S.order_id.nunique()), n_nights=int(S.night.nunique()),
             stake=round(float(S.stake.sum()), 4), actual=round(float(S.fee_cost.sum()), 6), cont=round(float(S.cont.sum()), 6),
             centicent=round(float(S.centicent.sum()), 6), ceil_fill=round(float(S.ceil_fill.sum()), 6), ceil_order=round(float(S.ceil_order.sum()), 6))
    if len(S) == 0: return r
    r['actual_over_cont'] = round(r['actual'] / r['cont'], 5) if r['cont'] else None
    r['excess_per_$1_stake'] = round((r['actual'] - r['cont']) / r['stake'], 6) if r['stake'] else None
    r['actual_fee_pct_of_stake'] = round(100 * r['actual'] / r['stake'], 3) if r['stake'] else None
    r['cont_fee_pct_of_stake'] = round(100 * r['cont'] / r['stake'], 3) if r['stake'] else None
    r['ceil_fill_pct_of_stake'] = round(100 * r['ceil_fill'] / r['stake'], 3) if r['stake'] else None
    r['ceil_order_pct_of_stake'] = round(100 * r['ceil_order'] / r['stake'], 3) if r['stake'] else None
    r['share_exact_match'] = {m: round(float(S['match_' + m].mean()), 4) for m in ['cont', 'centicent', 'ceil_fill']}
    r['median_fill_ratio_actual_over_cont'] = round(float((S.fee_cost / S.cont.replace(0, np.nan)).median()), 5)
    if boot and S.night.nunique() >= 3:
        g = S.groupby('night').agg(a=('fee_cost', 'sum'), c=('cont', 'sum'), s=('stake', 'sum')); a, c, s = g.a.values, g.c.values, g.s.values
        idx = rng.integers(0, len(g), (B, len(g))); A, C, St = a[idx].sum(1), c[idx].sum(1), s[idx].sum(1)
        r['ci95_actual_over_cont'] = [round(float(x), 5) for x in np.percentile(A / C, [2.5, 97.5])]
        r['ci95_excess_per_$1_stake'] = [round(float(x), 6) for x in np.percentile((A - C) / St, [2.5, 97.5])]
    elif boot: r['ci'] = 'TOO FEW NIGHTS (<3) for night bootstrap'
    return r

OUT['all_taker_buys'] = summ(df)
OUT['sells'] = summ(ALL[ALL.action == 'sell'], boot=False)
OUT['maker_fills'] = ALL[~ALL.is_taker][['created_time', 'ticker', 'count_fp', 'P', 'fee_cost', 'cont']].astype(str).to_dict('records')
for k in ['era', 'combo', 'stake_bucket', 'price_band', 'frac']:
    OUT['by_' + k] = {str(v): summ(S) for v, S in df.groupby(k, observed=True)}
cur = df[df.era != 'A_old_cent_rounding']
OUT['current_era'] = {'all': summ(cur)}
for k in ['combo', 'stake_bucket', 'price_band']:
    OUT['current_era']['by_' + k] = {str(v): summ(S) for v, S in cur.groupby(k, observed=True)}
nov = cur[cur.t >= '2026-11-01']; OUT['current_era']['nov2026_plus'] = summ(nov)
OUT['current_era']['nov2026_plus_by_stake_bucket'] = {str(v): summ(S) for v, S in nov.groupby('stake_bucket', observed=True)}
OUT['current_era']['nov2026_plus_by_combo'] = {str(v): summ(S) for v, S in nov.groupby('combo', observed=True)}
OUT['current_era']['nov2026_plus_by_price_band'] = {str(v): summ(S) for v, S in nov.groupby('price_band', observed=True)}
old_ = df[df.era == 'A_old_cent_rounding']
OUT['old_era_by_stake_bucket'] = {str(v): summ(S) for v, S in old_.groupby('stake_bucket', observed=True)}
OUT['old_era_by_combo'] = {str(v): summ(S) for v, S in old_.groupby('combo', observed=True)}
# order-level check vs hist_orders (accumulator rebates)
od2 = pd.DataFrame(O); od2['tf'] = od2.taker_fees_dollars.astype(float) + od2.maker_fees_dollars.astype(float)
fsum = ALL.groupby('order_id').fee_cost.sum()
j = od2.set_index('order_id').join(fsum, how='inner')
OUT['order_vs_fill_fees'] = dict(n_orders_joined=int(len(j)), sum_order_fees=round(float(j.tf.sum()), 6), sum_fill_fees=round(float(j.fee_cost.sum()), 6),
                                n_orders_abs_diff_gt_1e6=int(((j.tf - j.fee_cost).abs() > 1e-6).sum()), max_abs_diff=round(float((j.tf - j.fee_cost).abs().max()), 6))
# worst fills in the current era
w = cur.assign(ex=cur.excess).sort_values('ex', ascending=False).head(8)
OUT['current_era_largest_excess_fills'] = w[['created_time', 'ticker', 'action', 'count_fp', 'P', 'fee_cost', 'cont', 'centicent', 'ex']].round(6).astype(str).to_dict('records')
# what $1 at typical combo price costs
OUT['illustration_$1_combo'] = {str(p): dict(contracts=round(1 / p, 2), cont_fee=round(0.07 * (1 / p) * p * (1 - p), 6), fee_pct_of_stake=round(7 * (1 - p), 3),
                                ceil_cent_fee=math.ceil(round(0.07 * (1 - p) * 100, 6) - 1e-9) / 100) for p in [0.001, 0.003, 0.01, 0.05, 0.2]}
OUT['zero_fee_fills'] = ALL[ALL.fee_cost == 0][['created_time', 'ticker', 'is_taker', 'count_fp', 'P', 'cont']].astype(str).to_dict('records')
json.dump(OUT, open(os.path.join(H, 'exp133_idea170_fee_rounding_audit_results.json'), 'w'), indent=1, default=str)
def line(k, r):
    ci = r.get('ci95_excess_per_$1_stake', r.get('ci', '')); cr = r.get('ci95_actual_over_cont', '')
    return f"{k:<34} n={r['n_fills']:>4} nights={r['n_nights']:>3} stake=${r['stake']:>10.2f} actual=${r['actual']:>9.4f} cont=${r['cont']:>9.4f} centicent=${r['centicent']:>9.4f} ceil_fill=${r['ceil_fill']:>8.2f} ceil_order=${r['ceil_order']:>8.2f} act/cont={r.get('actual_over_cont')} {cr} excess/$1={r.get('excess_per_$1_stake')} {ci} fee%stake act={r.get('actual_fee_pct_of_stake')} ceil_order={r.get('ceil_order_pct_of_stake')} exact={r.get('share_exact_match')}"
print(line('ALL taker buys', OUT['all_taker_buys']))
for g in ['by_era', 'by_combo', 'by_stake_bucket', 'by_price_band', 'by_frac']:
    for k, r in OUT[g].items(): print(line(g + ':' + k, r))
print('--- since 2026-06-20 (eras B+C)'); print(line('all', OUT['current_era']['all']))
for g in ['by_combo', 'by_stake_bucket', 'by_price_band']:
    for k, r in OUT['current_era'][g].items(): print(line(g + ':' + k, r))
print('--- Nov 1 2026+'); print(line('all', OUT['current_era']['nov2026_plus']))
for g in ['nov2026_plus_by_stake_bucket', 'nov2026_plus_by_combo', 'nov2026_plus_by_price_band']:
    for k, r in OUT['current_era'][g].items(): print(line(g + ':' + k, r))
print('--- old era by stake'); [print(line(k, r)) for k, r in OUT['old_era_by_stake_bucket'].items()]
print('--- old era by combo'); [print(line(k, r)) for k, r in OUT['old_era_by_combo'].items()]
print('sells', line('sells', OUT['sells'])); print('makers', OUT['maker_fills']); print('orders', OUT['order_vs_fill_fees']); print('eras', OUT['era_detection'])
print(json.dumps(OUT['exact_match_by_month'])); print(json.dumps(OUT['illustration_$1_combo']))
