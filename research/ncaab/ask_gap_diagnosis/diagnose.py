#!/usr/bin/env python3
"""NS-5 diagnosis per PREREG.md. Paper only."""
import json, sys
from pathlib import Path
import numpy as np, pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, logit

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SEED, B = 20261223, 2000
MK = {'KXNCAAMBGAME': 'GAME', 'KXNCAAMBSPREAD': 'SPREAD', 'KXNCAAMBTOTAL': 'TOTAL', 'KXNCAAMB1H': '1H',
      'KXNCAAMB1HSPREAD': '1HSPREAD', 'KXNCAAMB1HTOTAL': '1HTOTAL', 'KXNCAAMBTEAMTOTAL': 'TEAMTOTAL'}
EPS = 1e-6

def brier(p, y): return (p - y) ** 2
def ll(p, y):
    p = np.clip(p, EPS, 1 - EPS); return -(y * np.log(p) + (1 - y) * np.log(1 - p))

def cboot(df, col, seed=SEED):
    if len(df) == 0: return None
    g = df.groupby('game_id')[col].agg(['sum', 'count'])
    s, c = g['sum'].to_numpy(float), g['count'].to_numpy(float)
    k = len(s); obs = s.sum() / c.sum()
    if k < 2: return dict(mean=float(obs), lo=None, hi=None)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, k, size=(B, k))
    bs = s[idx].sum(1) / c[idx].sum(1)
    lo, hi = np.quantile(bs, [0.025, 0.975])
    return dict(mean=float(obs), lo=float(lo), hi=float(hi))

def summ(d, label, extra=None):
    r = dict(slice=label, n=int(len(d)), games=int(d.game_id.nunique()), n_days=int(d.pt_date.nunique()))
    if len(d) == 0: return r
    y = d.outcome.to_numpy(float)
    r.update(hit=float(y.mean()), mean_model=float(d.p_model.mean()), mean_ask=float(d.ya.mean()), mean_mid=float(d.mid.mean()),
             cal_gap_model=float(d.p_model.mean() - y.mean()), cal_gap_ask=float(d.ya.mean() - y.mean()),
             cal_gap_mid=float(d.mid.mean() - y.mean()),
             brier_model=float(brier(d.p_model, y).mean()), brier_ask=float(brier(d.ya, y).mean()), brier_mid=float(brier(d.mid, y).mean()))
    for k, v in [('dB_ask', cboot(d, 'dB_ask')), ('dLL_ask', cboot(d, 'dLL_ask')), ('dB_mid', cboot(d, 'dB_mid')), ('dLL_mid', cboot(d, 'dLL_mid'))]:
        r[k] = v
    r['too_short'] = r['n_days'] < 14
    if extra: r.update(extra)
    return r

def add_metrics(d):
    y = d.outcome.to_numpy(float)
    d['dB_ask'] = brier(d.p_model, y) - brier(d.ya, y)
    d['dLL_ask'] = ll(d.p_model, y) - ll(d.ya, y)
    d['dB_mid'] = brier(d.p_model, y) - brier(d.mid, y)
    d['dLL_mid'] = ll(d.p_model, y) - ll(d.mid, y)
    return d

c = pd.read_parquet(HERE / 'contracts.parquet')
c['market'] = c.series.map(MK)
base = c[c.p_model.notna() & c.ask_ok].copy()
allp = add_metrics(base[base.two_sided].copy())
fr = allp[allp.lag_min <= 60].copy()
stale = allp[allp.lag_min > 60].copy()

phys = pd.read_parquet(ROOT / 'research/ncaab/creative_angles/phys_features.parquet', columns=['game_id', 'major_vs_nonmajor_signed']).drop_duplicates('game_id')
fr = fr.merge(phys, on='game_id', how='left')
MAJOR = {2, 4, 7, 8, 23}
hm, am = fr.home_conference.isin(MAJOR), fr.away_conference.isin(MAJOR)
fr['tier'] = np.select([hm & am, ~hm & ~am & fr.home_conference.notna() & fr.away_conference.notna(), hm ^ am],
                       ['major_v_major', 'nonmajor_v_nonmajor', 'major_v_nonmajor'], default='missing_conf')
fr['exp_bin'] = pd.cut(fr.min_games, [-1, 2, 5, 8, 999], labels=['0-2', '3-5', '6-8', '9+']).astype(object)
fr['hour_bin'] = pd.cut(fr.tip_hour_pt, [-1, 11, 15, 18, 23], labels=['<12PT', '12-15PT', '16-18PT', '19-23PT']).astype(object)

out = dict(prereg='research/ncaab/ask_gap_diagnosis/PREREG.md', seed=SEED, boot=B)
out['coverage'] = dict(settled_rows=int(len(c)), scorable_rows=int(len(base)), fresh_rows=int(len(fr)), fresh_games=int(fr.game_id.nunique()),
                       fresh_dates=sorted(fr.pt_date.unique().tolist()), stale_rows=int(len(stale)),
                       allpretip_twosided_rows=int(len(allp)))

# ---- breakdowns
bd = dict(by_market=[], by_band=[], by_side=[], by_age=[], by_hour=[], by_date=[], sensitivity=[])
for m in MK.values():
    bd['by_market'].append(summ(fr[fr.market == m], m))
bd['by_market'].append(summ(fr, 'ALL'))
bd['by_market'].append(summ(fr[fr.market.isin(['GAME', 'SPREAD', 'TOTAL'])], 'FULLGAME_3'))

bands = [0, .10, .25, .40, .60, .75, .90, 1.0001]
fr['band'] = pd.cut(fr.ya, bands, right=False).astype(str)
for m in list(MK.values()) + ['ALL', 'FULLGAME_3']:
    dm = fr if m == 'ALL' else (fr[fr.market.isin(['GAME', 'SPREAD', 'TOTAL'])] if m == 'FULLGAME_3' else fr[fr.market == m])
    for b, d in dm.groupby('band'):
        bd['by_band'].append(summ(d, f'{m}|ask{b}'))

# sides
fr['model_favors_yes'] = fr.p_model >= 0.5
# favorite: YES team model margin > 0 (spreads/ML/1H spread/1H/team total use side)
fr['yes_team_is_fav'] = np.where(fr.series.isin(['KXNCAAMB1HSPREAD']), fr.side * fr.mean_h1_margin > 0, fr.side * fr.mean_margin > 0)
for m in MK.values():
    dm = fr[fr.market == m]
    for v in [True, False]:
        bd['by_side'].append(summ(dm[dm.model_favors_yes == v], f'{m}|' + ('model_YES_favored(p>=.5)' if v else 'model_NO_favored(p<.5)')))
    if m in ('TOTAL', '1HTOTAL'):
        pass
    if m in ('GAME', 'SPREAD', '1HSPREAD', 'TEAMTOTAL', '1H'):
        for v in [True, False]:
            x = dm[dm.side.isin([1.0, -1.0])]
            bd['by_side'].append(summ(x[x.yes_team_is_fav == v], f'{m}|' + ('YES_team_model_favorite' if v else 'YES_team_model_underdog')))
    if m in ('GAME', 'SPREAD', '1HSPREAD', 'TEAMTOTAL'):
        for v in [1.0, -1.0]:
            bd['by_side'].append(summ(dm[dm.side == v], f'{m}|' + ('YES=home_team' if v == 1 else 'YES=away_team')))

for m in list(MK.values()) + ['ALL']:
    for nm, d in [('fresh<=60', fr), ('stale>60', stale)]:
        x = d if m == 'ALL' else d[d.market == m]
        bd['by_age'].append(summ(x, f'{m}|{nm}'))
    x = allp if m == 'ALL' else allp[allp.market == m]
    bd['sensitivity'].append(summ(x, f'{m}|ALLPRETIP_twosided'))
    x = base if m == 'ALL' else base[base.market == m]
    x = add_metrics(x.copy()); x['mid'] = x.mid.fillna(x.ya)
    bd['sensitivity'].append(summ(x, f'{m}|ALLPRETIP_any_ask'))
for lag_lab, lo_, hi_ in [('<=15', 0, 15), ('15-60', 15, 60), ('60-240', 60, 240), ('>240', 240, 1e9)]:
    x = allp[(allp.lag_min > lo_) & (allp.lag_min <= hi_)] if lag_lab != '<=15' else allp[allp.lag_min <= 15]
    bd['by_age'].append(summ(x, f'ALL|lag_{lag_lab}'))
for m in ['ALL', 'FULLGAME_3']:
    dm = fr if m == 'ALL' else fr[fr.market.isin(['GAME', 'SPREAD', 'TOTAL'])]
    for h, d in dm.groupby('hour_bin'):
        bd['by_hour'].append(summ(d, f'{m}|{h}'))
for dt, d in fr.groupby('pt_date'):
    bd['by_date'].append(summ(d, f'ALL|{dt}'))
    bd['by_date'].append(summ(d[d.market.isin(['GAME', 'SPREAD', 'TOTAL'])], f'FULLGAME_3|{dt}'))
out['breakdown'] = bd

# context slices
ctx = []
for col in ['tier', 'exp_bin', 'neutral']:
    for m in ['GAME', 'SPREAD', 'TOTAL', 'FULLGAME_3', 'ALL']:
        dm = fr if m == 'ALL' else (fr[fr.market.isin(['GAME', 'SPREAD', 'TOTAL'])] if m == 'FULLGAME_3' else fr[fr.market == m])
        for v, d in dm.groupby(col):
            ctx.append(summ(d, f'{m}|{col}={v}'))
out['context'] = ctx
out['dec1415'] = [summ(fr[~fr.pt_date.isin(['2026-12-14', '2026-12-15'])], 'ALL|excl_Dec14_15'),
                  summ(fr[fr.pt_date.isin(['2026-12-14', '2026-12-15'])], 'ALL|Dec14_15')]

# ---- forward tracker leg sample (reconciliation + leg-selection view)
ft = pd.read_parquet('/tmp/ncaab_agd/ft_ncaab.parquet')
out['ft'] = dict(n=int(len(ft)), games=int(ft.game_id.nunique()))

json.dump(out, open(HERE / 'results_breakdown.json', 'w'), indent=1, default=str)
fr.to_parquet(HERE / 'fresh_contracts.parquet', index=False)

def fmt(r):
    if r['n'] == 0: return f"{r['slice']}: n=0"
    f = lambda x: 'n/a' if x is None or x['lo'] is None else f"{x['mean']:+.5f} [{x['lo']:+.5f},{x['hi']:+.5f}]"
    return (f"{r['slice']:<44} n={r['n']:6d} g={r['games']:4d} d={r['n_days']:2d}{' TS' if r['too_short'] else '   '} "
            f"hit={r['hit']:.3f} pm={r['mean_model']:.3f} ask={r['mean_ask']:.3f} mid={r['mean_mid']:.3f} "
            f"dBask={f(r['dB_ask'])} dLLask={f(r['dLL_ask'])} dBmid={f(r['dB_mid'])}")
for k, v in bd.items():
    print('=====', k)
    for r in v: print(fmt(r))
print('===== context')
for r in ctx: print(fmt(r))
for r in out['dec1415']: print(fmt(r))
print(out['coverage'])
