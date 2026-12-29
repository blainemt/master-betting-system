#!/usr/bin/env python3
"""Post-hoc robustness diagnostics for NS-4 Angle 2 candidate cells (labeled POST-HOC; not preregistered).
Adds loss counts, a one-extra-loss stress, fee-at-order-level note inputs, and overlap between candidate cells.
Rebuilds the Angle 2 leg tables with the same definitions as analyze_creative_angles.py. Paper only.
"""
import json
from pathlib import Path
import numpy as np, pandas as pd
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
FEE = 0.07
fee = lambda a: FEE * a * (1 - a)
games = pd.read_parquet(ROOT / 'data/cbb/games.parquet', columns=['game_id', 'start_utc'])
snap = pd.read_parquet(HERE / 'settled_snapshot_20261222_2150.parquet')
for c in ['ya', 'yb']:
    snap[c] = pd.to_numeric(snap[c], errors='coerce')
snap['start'] = pd.to_datetime(snap.game_id.map(games.set_index('game_id').start_utc), utc=True)
snap['lag_min'] = (snap.start - pd.to_datetime(snap.observed_at, utc=True)).dt.total_seconds() / 60
snap['fresh'] = snap.lag_min <= 60
snap['ptdate'] = snap.start.dt.tz_convert('America/Los_Angeles').dt.date.astype(str)
snap['quote_ok'] = (snap.yb > 0) & (snap.ya < 1) & (snap.yb <= snap.ya)
ml = snap[snap.series == 'KXNCAAMBGAME'].copy(); ml['mid'] = (ml.ya + ml.yb) / 2
cnt = ml.groupby('game_id').mid.nunique(); tied = set(cnt[cnt < 2].index)
fav = ml.sort_values('mid').groupby('game_id').tail(1)[['game_id', 'side', 'ya']].rename(columns={'side': 'fav_side', 'ya': 'fav_ml_ask'})
fav = fav[~fav.game_id.isin(tied)]
x0 = snap[(snap.series == 'KXNCAAMBSPREAD') & snap.quote_ok].merge(fav[['game_id', 'fav_side']], on='game_id')
x0 = x0[x0.side == x0.fav_side].copy(); x0['mid'] = (x0.ya + x0.yb) / 2
lad = x0[x0.mid >= 0.5].groupby('game_id').strike.max(); has = x0.groupby('game_id').size()
ms = pd.Series(np.where(has.index.isin(lad.index), lad.reindex(has.index).values, 0.5), index=has.index)
fav['mkt_spread'] = ms.reindex(fav.game_id).values

def cushions(series):
    x = snap[(snap.series == series) & snap.quote_ok & snap.strike.notna()].merge(fav[['game_id', 'fav_side', 'fav_ml_ask', 'mkt_spread']], on='game_id')
    d = x[x.side == -x.fav_side].copy(); d['a'] = 1 - d.yb; d['y'] = 1 - d.outcome
    d = d[(d.a >= 0.01) & (d.a <= 0.99)].copy()
    d['r'] = (d.y - d.a - fee(d.a)) * 100
    return d

S = cushions('KXNCAAMBSPREAD'); H = cushions('KXNCAAMB1HSPREAD')
cells = {
    'SPREAD|ML>=0.85|cushion_+8.5..+12.5': S[(S.fav_ml_ask >= 0.85) & S.strike.between(8.5, 12.5)],
    'SPREAD|MKTSPR>=10.5|cushion_+8.5..+12.5': S[(S.mkt_spread >= 10.5) & S.strike.between(8.5, 12.5)],
    'SPREAD|ML>=0.80|cushion_+13.5+': S[(S.fav_ml_ask >= 0.80) & (S.strike >= 13.5)],
    '1HSPREAD|ML>=0.75|cushion_+1.5..+3.5': H[(H.fav_ml_ask >= 0.75) & H.strike.between(1.5, 3.5)],
    '1HSPREAD|ML>=0.80|cushion_+1.5..+3.5': H[(H.fav_ml_ask >= 0.80) & H.strike.between(1.5, 3.5)],
    '1HSPREAD|ML>=0.75|ask_[0.90,0.95)': H[(H.fav_ml_ask >= 0.75) & (H.a >= 0.90) & (H.a < 0.95)],
    '1HSPREAD|MKTSPR>=7.5|ask_[0.90,0.95)': H[(H.mkt_spread >= 7.5) & (H.a >= 0.90) & (H.a < 0.95)],
    '1HSPREAD|MKTSPR>=10.5|cushion_+1.5..+3.5': H[(H.mkt_spread >= 10.5) & H.strike.between(1.5, 3.5)],
}
out = {}
for k, d in cells.items():
    n = len(d); losses = int((d.y == 0).sum())
    # stress: add one hypothetical extra losing leg priced at the cell mean ask
    a_bar = d.a.mean()
    stressed = (d.r.sum() + ((0 - a_bar - fee(a_bar)) * 100)) / (n + 1)
    # break-even: number of extra losses (at mean ask) that would bring mean r to 0
    win_gain = ((1 - a_bar - fee(a_bar)) * 100)
    loss_cost = (a_bar + fee(a_bar)) * 100
    extra_to_zero = d.r.sum() / loss_cost if loss_cost > 0 else None
    # fee if rounded up to the next cent on a 1-contract order vs formula fee
    out[k] = dict(n_legs=int(n), n_games=int(d.game_id.nunique()), n_dates=int(d.ptdate.nunique()), losses=losses,
                  losing_games=int(d[d.y == 0].game_id.nunique()), hit=float(d.y.mean()), mean_ask=float(a_bar),
                  r_mean=float(d.r.mean()), r_if_one_extra_loss=float(stressed),
                  extra_losses_to_zero=float(extra_to_zero) if extra_to_zero is not None else None,
                  fresh_share=float(d.fresh.mean()),
                  legs_per_game=float(n / d.game_id.nunique()),
                  date_counts={str(a): int(b) for a, b in d.groupby('ptdate').size().items()})
# overlap among 1H candidate cells
keys = ['1HSPREAD|ML>=0.75|cushion_+1.5..+3.5', '1HSPREAD|ML>=0.80|cushion_+1.5..+3.5', '1HSPREAD|ML>=0.75|ask_[0.90,0.95)', '1HSPREAD|MKTSPR>=7.5|ask_[0.90,0.95)']
ov = {}
for i in keys:
    for j in keys:
        if i < j:
            a, b = set(cells[i].ticker), set(cells[j].ticker)
            ov[f'{i} <> {j}'] = dict(shared_legs=len(a & b), shared_games=len(set(cells[i].game_id) & set(cells[j].game_id)))
out['overlap'] = ov
# 1H cushions detail: list losing legs in the 1H +1.5..+3.5 ML>=0.75 cell
d = cells['1HSPREAD|ML>=0.75|cushion_+1.5..+3.5']
out['losing_legs_1H_ML75_cushion_1.5_3.5'] = d[d.y == 0][['ticker', 'ptdate', 'strike', 'a', 'fav_ml_ask']].to_dict('records')
d = cells['1HSPREAD|ML>=0.75|ask_[0.90,0.95)']
out['losing_legs_1H_ML75_ask_90_95'] = d[d.y == 0][['ticker', 'ptdate', 'strike', 'a', 'fav_ml_ask']].to_dict('records')
(HERE / 'angle2_posthoc_diagnostics.json').write_text(json.dumps(out, indent=1, default=str))
print(json.dumps(out, indent=1, default=str))
