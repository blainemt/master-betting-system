#!/usr/bin/env python3
"""First edge test: walk-forward calibrated P(over k) for 2026 starts vs Kalshi 2026 settled K / outs markets.
Price = last hourly candle whose end <= first pitch (strictly pregame): YES cost = yes_ask, NO cost = 1 - yes_bid.
Fee per contract = ceil(0.07*p*(1-p)*100)/100 at the traded price (same formula as engine/venue.py kalshi_cost, read only).
Usage: kalshi_edge_test.py <preds variant: iso1|raw_full|iso2>"""
import os, sys, json, unicodedata, math, numpy as np, pandas as pd
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'); D = os.path.join(ROOT, 'data'); OUT = os.path.dirname(os.path.abspath(__file__))
V = sys.argv[1] if len(sys.argv) > 1 else 'iso1'
def nrm(s): return ''.join(c for c in unicodedata.normalize('NFKD', s) if not unicodedata.combining(c)).lower().replace('.', '').replace("'", '').replace('-', ' ').strip()
def fee(p): return math.ceil(round(0.07 * p * (1 - p) * 100, 6)) / 100
P = pd.read_parquet(f'{D}/features/k_outs_oos_preds' + ('' if V == 'iso1' else f'_{V}') + '.parquet'); P = P[P.season == 2026]
g = pd.read_parquet(f'{D}/games/2026.parquet')[['game_pk', 'official_date', 'game_utc']]
st = pd.read_parquet(f'{D}/box_pit/2026.parquet'); st = st[st.is_starter == 1][['game_pk', 'player_id', 'name']].merge(g, on='game_pk'); st['nn'] = st.name.map(nrm)
MON = {m: i + 1 for i, m in enumerate(['JAN', 'FEB', 'MAR', 'APR', 'MAY', 'JUN', 'JUL', 'AUG', 'SEP', 'OCT', 'NOV', 'DEC'])}
rows = []
for series, tgt in (('KXMLBKS', 'k'), ('KXMLBOUTS', 'outs')):
    m = pd.read_parquet(f'{D}/kalshi/{series}_settled.parquet'); m = m[m.result.isin(['yes', 'no'])]
    cand = {}
    for ln in open(f'{D}/kalshi/candles_{series}.jsonl'):
        o = json.loads(ln); cand[o['t']] = o['c']
    m = m[m.ticker.isin(cand)]
    for r in m.itertuples():
        ev = r.event_ticker.split('-')[1]; d = f"20{ev[:2]}-{MON[ev[2:5]]:02d}-{ev[5:7]}"
        name = nrm(r.title.split(':')[0]); k = int(r.ticker.rsplit('-', 1)[1])
        s = st[(st.official_date == d) & (st.nn == name)]
        if len(s) != 1: rows.append(dict(series=series, ticker=r.ticker, matched=0)); continue
        s = s.iloc[0]; start = int(pd.Timestamp(s.game_utc).timestamp())
        cs = [c for c in cand[r.ticker] if c['ts'] <= start and c['bid'] is not None and c['ask'] is not None]
        if not cs: rows.append(dict(series=series, ticker=r.ticker, matched=1, priced=0)); continue
        c = cs[-1]; pr = P[(P.game_pk == s.game_pk) & (P.player_id == s.player_id) & (P.target == tgt)]
        col = f'p_ge_{k}'
        if pr.empty or col not in pr or pd.isna(pr.iloc[0][col]): rows.append(dict(series=series, ticker=r.ticker, matched=1, priced=1, in_ladder=0)); continue
        rows.append(dict(series=series, tgt=tgt, ticker=r.ticker, matched=1, priced=1, in_ladder=1, k=k, p=float(pr.iloc[0][col]), bid=float(c['bid']), ask=float(c['ask']),
                         hrs_before=(start - c['ts']) / 3600, yes=int(r.result == 'yes')))
R = pd.DataFrame(rows); R.to_parquet(f'{D}/features/kalshi_edge_rows_{V}.parquet', index=False)
cov = R.groupby('series').agg(markets=('ticker', 'size'), matched=('matched', 'sum'), priced=('priced', 'sum'), in_ladder=('in_ladder', 'sum')); print(cov.to_string())
E = R[R.in_ladder == 1].copy()
E = E[(E.ask > 0) & (E.ask < 1) & (E.bid >= 0) & (E.bid < 1)]
print('pregame candle hrs before first pitch median', round(E.hrs_before.median(), 2), 'p90', round(E.hrs_before.quantile(.9), 2))
# YES side trade and NO side trade at displayed prices, net of fee
E['yes_cost'] = E.ask + E.ask.map(fee); E['no_ask'] = 1 - E.bid; E['no_cost'] = E.no_ask + E.no_ask.map(fee)
E['ev_yes'] = E.p - E.yes_cost; E['ev_no'] = (1 - E.p) - E.no_cost
E['pl_yes'] = E.yes - E.yes_cost; E['pl_no'] = (1 - E.yes) - E.no_cost
E['spread'] = E.ask - E.bid
def summarize(df, side):
    if side == 'yes': pm, hit, cost, ev, pl = df.p, df.yes, df.yes_cost, df.ev_yes, df.pl_yes
    else: pm, hit, cost, ev, pl = 1 - df.p, 1 - df.yes, df.no_cost, df.ev_no, df.pl_no
    n = len(df); se = float(pl.std(ddof=1) / np.sqrt(n)) if n > 1 else float('nan')
    return dict(n=n, model_p=round(float(pm.mean()), 4), hit=round(float(hit.mean()), 4), avg_cost_incl_fee=round(float(cost.mean()), 4), pred_ev_per_dollar=round(float(ev.mean()), 4), realized_pl_per_contract=round(float(pl.mean()), 4), se=round(se, 4))
res = {'coverage': cov.reset_index().to_dict('records'), 'variant': V}
BANDS = [(0.5, 0.6), (0.6, 0.7), (0.7, 0.8), (0.8, 0.9), (0.9, 1.01)]
for tgt in ('k', 'outs'):
    D_ = E[E.tgt == tgt]; res[tgt] = {}
    for side in ('yes', 'no'):
        key = (lambda df: df.p) if side == 'yes' else (lambda df: 1 - df.p)
        bands = {}
        for a, b in BANDS:
            x = D_[(key(D_) >= a) & (key(D_) < b)]
            if len(x) >= 20: bands[f'{int(a*100)}-{min(int(b*100),100)}'] = summarize(x, side)
        sel = D_[(D_.ev_yes if side == 'yes' else D_.ev_no) > 0.0]
        sel2 = D_[(D_.ev_yes if side == 'yes' else D_.ev_no) > 0.05]
        res[tgt][side] = dict(by_model_p_band=bands, all=summarize(D_, side), ev_gt_0=summarize(sel, side) if len(sel) > 1 else None, ev_gt_5c=summarize(sel2, side) if len(sel2) > 1 else None)
    # market calibration: does ask predict outcome?
    res[tgt]['market_calibration_yes'] = {f'{int(a*100)}-{int(b*100)}': dict(n=len(x), ask=round(float(x.ask.mean()), 4), hit=round(float(x.yes.mean()), 4)) for a, b in [(0, .1), (.1, .3), (.3, .5), (.5, .7), (.7, .9), (.9, 1.01)] for x in [D_[(D_.ask >= a) & (D_.ask < b)]] if len(x) >= 20}
    res[tgt]['model_vs_market_brier'] = dict(model=round(float(((D_.p - D_.yes) ** 2).mean()), 4), market_mid=round(float((((D_.ask + D_.bid) / 2 - D_.yes) ** 2).mean()), 4), n=len(D_))
json.dump(res, open(f'{OUT}/kalshi_edge_results_{V}.json', 'w'), indent=1); print(json.dumps(res, indent=1)[:6000])
