#!/usr/bin/env python3
"""Kalshi 2026 edge test v2: any player-prop series, several price snapshots, and an out-of-sample market blend.
Usage: kalshi_edge2.py <label> <preds.parquet> SERIES:target [SERIES:target ...]
  preds: rows (game_pk, player_id, season, target, p_ge_<k>...) from a walk-forward run (2026 rows are out of sample).
Snapshots: 'pre' = last hourly candle ending <= first pitch; 'h3_6' = last candle ending in [start-6h, start-3h].
Blend: logistic regression on [logit(model p), logit(mid)] fit only on earlier months of 2026, applied to the next month (walk-forward).
Costs: YES = ask + fee, NO = (1 - bid) + fee, fee = ceil(0.07 p (1-p) 100)/100 (engine/venue.py formula, read only).
SEs are clustered by player-game (all rungs of one player in one game form one cluster)."""
import os, sys, json, math, unicodedata, numpy as np, pandas as pd
from sklearn.linear_model import LogisticRegression
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'); D = os.path.join(ROOT, 'data'); OUT = os.path.dirname(os.path.abspath(__file__))
LABEL, PF = sys.argv[1], sys.argv[2]; SER = [a.split(':') for a in sys.argv[3:]]
def nrm(s): return ''.join(c for c in unicodedata.normalize('NFKD', s) if not unicodedata.combining(c)).lower().replace('.', '').replace("'", '').replace('-', ' ').replace(' jr', '').replace(' sr', '').replace(' ii', '').strip()
def fee(p): return math.ceil(round(0.07 * p * (1 - p) * 100, 6)) / 100
MON = {m: i + 1 for i, m in enumerate(['JAN', 'FEB', 'MAR', 'APR', 'MAY', 'JUN', 'JUL', 'AUG', 'SEP', 'OCT', 'NOV', 'DEC'])}
P = pd.read_parquet(PF); P = P[P.season == 2026].set_index(['game_pk', 'player_id', 'target'])
g = pd.read_parquet(f'{D}/games/2026.parquet')[['game_pk', 'official_date', 'game_utc']]
pit = pd.read_parquet(f'{D}/box_pit/2026.parquet'); pit = pit[pit.is_starter == 1][['game_pk', 'player_id', 'name']]
bat = pd.read_parquet(f'{D}/box_bat/2026.parquet'); bat = (bat if os.environ.get('BAT_ALL') == '1' else bat[bat.starter == 1])[['game_pk', 'player_id', 'name']]   # BAT_ALL=1: every batter who appeared (projected-lineup preds)
ppl = {'pit': pit.merge(g, on='game_pk'), 'bat': bat.merge(g, on='game_pk')}
for v in ppl.values(): v['nn'] = v.name.map(nrm); v['ts'] = (pd.to_datetime(v.game_utc, utc=True) - pd.Timestamp('1970-01-01', tz='UTC')).dt.total_seconds().astype('int64')
IDX = {k: v.groupby(['official_date', 'nn']).indices for k, v in ppl.items()}
rows = []
for series, tgt in SER:
    who = 'pit' if tgt in ('k', 'outs') else 'bat'; pp = ppl[who]; idx = IDX[who]
    m = pd.read_parquet(f'{D}/kalshi/{series}_settled.parquet'); m = m[m.result.isin(['yes', 'no'])]
    cand = {}
    if os.environ.get('CANDLES2') == '1':   # broad parquet sample (scripts/pull_kalshi_candles2.py)
        sys.path.insert(0, OUT); from kalshi_common import candles as _c
        for t_, x_ in _c(series).groupby('ticker'): cand[t_] = [dict(ts=int(a), bid=b, ask=c) for a, b, c in zip(x_.ts, x_.bid, x_.ask)]
    else:
        for ln in open(f'{D}/kalshi/candles_{series}.jsonl'):
            o = json.loads(ln); cand[o['t']] = o['c']
    m = m[m.ticker.isin(cand)]
    for r in m.itertuples():
        ev = r.event_ticker.split('-')[1]; d = f"20{ev[:2]}-{MON[ev[2:5]]:02d}-{ev[5:7]}"
        name = nrm(r.title.split(':')[0]); k = int(r.ticker.rsplit('-', 1)[1])
        ii = idx.get((d, name))
        if ii is None: rows.append(dict(series=series, matched=0)); continue
        s = pp.iloc[ii]
        if len(s) > 1:  # doubleheader: pick the game nearest the ticker's ET hour
            et = pd.Timestamp(f'{d} {ev[7:9]}:{ev[9:11]}', tz='America/New_York').timestamp(); s = s.iloc[[int(np.argmin(abs(s.ts - et)))]]
        s = s.iloc[0]; start = int(s.ts)
        key = (s.game_pk, s.player_id, tgt); col = f'p_ge_{k}'
        if key not in P.index or col not in P.columns: rows.append(dict(series=series, matched=1, in_ladder=0)); continue
        p = P.loc[key, col]; p = float(p.iloc[0] if isinstance(p, pd.Series) else p)
        if np.isnan(p): rows.append(dict(series=series, matched=1, in_ladder=0)); continue
        q = [c for c in cand[r.ticker] if c['bid'] is not None and c['ask'] is not None]
        base = dict(series=series, tgt=tgt, matched=1, in_ladder=1, ticker=r.ticker, cl=f'{s.game_pk}-{s.player_id}', date=d, k=k, p=p, yes=int(r.result == 'yes'))
        for snap, lo, hi in (('pre', 0, 0), ('h3_6', 3, 6)):
            cs = [c for c in q if start - hi * 3600 <= c['ts'] <= start - lo * 3600] if snap != 'pre' else [c for c in q if c['ts'] <= start]
            if cs: c = cs[-1]; rows.append({**base, 'snap': snap, 'bid': float(c['bid']), 'ask': float(c['ask']), 'hrs_before': (start - c['ts']) / 3600})
R = pd.DataFrame(rows); print(R.groupby("series")[[c for c in ("matched","in_ladder") if c in R]].sum())
cov = R.drop_duplicates(subset=[c for c in ('ticker', 'series') if c in R]).groupby('series').agg(markets=('matched', 'size'), matched=('matched', 'sum'), in_ladder=('in_ladder', 'sum')).reset_index().to_dict('records')
E = R[(R.in_ladder == 1) & R.snap.notna()].copy(); E = E[(E.ask > 0) & (E.ask < 1) & (E.bid >= 0) & (E.bid < E.ask)]
E['mid'] = (E.ask + E.bid) / 2; E['month'] = E.date.str[:7]
E['yes_cost'] = E.ask + E.ask.map(fee); E['no_ask'] = 1 - E.bid; E['no_cost'] = E.no_ask + E.no_ask.map(fee)
lg = lambda x: np.log(np.clip(x, .01, .99) / (1 - np.clip(x, .01, .99)))
# walk-forward blend by month, per target and snapshot
E['blend'] = np.nan
for (tgt, snap), x in E.groupby(['tgt', 'snap']):
    months = sorted(x.month.unique())
    for i, mth in enumerate(months[1:], 1):
        tr = x[x.month < mth]; te = x[x.month == mth]
        if len(tr) < 200: continue
        lr = LogisticRegression(C=10).fit(np.column_stack([lg(tr.p), lg(tr.mid)]), tr.yes)
        E.loc[te.index, 'blend'] = lr.predict_proba(np.column_stack([lg(te.p), lg(te.mid)]))[:, 1]
def cl_se(v, cl):
    d = pd.DataFrame({'v': v.values, 'c': cl.values}); s = d.groupby('c').v.agg(['sum', 'size']); n = len(d); mu = d.v.mean()
    return float(np.sqrt(((s['sum'] - s['size'] * mu) ** 2).sum()) / n)
def ll(p, y): p = np.clip(p, 1e-3, 1 - 1e-3); return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))
def trade(x, prob, side, thr):
    ev = (x[prob] - x.yes_cost) if side == 'yes' else ((1 - x[prob]) - x.no_cost); s = x[ev > thr]
    if len(s) < 2: return dict(n=len(s))
    pl = (s.yes - s.yes_cost) if side == 'yes' else ((1 - s.yes) - s.no_cost)
    return dict(n=len(s), clusters=int(s.cl.nunique()), avg_cost=round(float((s.yes_cost if side == 'yes' else s.no_cost).mean()), 4), pred_ev=round(float(ev[ev > thr].mean()), 4),
                pl=round(float(pl.mean()), 4), se=round(cl_se(pl, s.cl), 4))
res = dict(label=LABEL, preds=os.path.basename(PF), coverage=cov, results={})
for (tgt, snap), x in E.groupby(['tgt', 'snap']):
    o = dict(n=len(x), clusters=int(x.cl.nunique()), hrs_before_median=round(float(x.hrs_before.median()), 2), base_rate=round(float(x.yes.mean()), 4))
    o['score_all'] = {nm: dict(brier=round(float(((x[nm] - x.yes) ** 2).mean()), 4), logloss=round(ll(x[nm], x.yes), 4)) for nm in ('p', 'mid')}
    b = x[x.blend.notna()]; o['n_blend_test'] = len(b); o['blend_test_months'] = sorted(b.month.unique().tolist())
    o['score_blend_rows'] = {nm: dict(brier=round(float(((b[nm] - b.yes) ** 2).mean()), 4), logloss=round(ll(b[nm], b.yes), 4)) for nm in ('p', 'mid', 'blend')} if len(b) else {}
    if len(b):
        d_ = ((b.blend - b.yes) ** 2) - ((b.mid - b.yes) ** 2); o['blend_minus_mid_brier'] = dict(mean=round(float(d_.mean()), 5), se=round(cl_se(d_, b.cl), 5))
    o['trades'] = {f'{prob}_{side}_ev>{thr}': (trade(b if prob == 'blend' else x, prob, side, thr)) for prob in ('p', 'blend') for side in ('yes', 'no') for thr in (0.0, 0.03, 0.05)}
    o['trades']['all_yes'] = trade(x.assign(one=1.0), 'one', 'yes', -9); o['trades']['all_no'] = trade(x.assign(z=0.0), 'z', 'no', -9)
    res['results'][f'{tgt}_{snap}'] = o
E.to_parquet(f'{D}/features/kalshi_edge2_rows_{LABEL}.parquet', index=False)
json.dump(res, open(f'{OUT}/kalshi_edge2_{LABEL}.json', 'w'), indent=1)
for k_, o in res['results'].items():
    print(k_, 'n', o['n'], 'cl', o['clusters'], 'h', o['hrs_before_median'], 'all', o['score_all'], '| blend rows', o['n_blend_test'], o['score_blend_rows'], o.get('blend_minus_mid_brier'))
    for t_, v in o['trades'].items():
        if v.get('n', 0) >= 2: print('   ', t_, v)
