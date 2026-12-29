#!/usr/bin/env python3
"""NS-5 reconciliation: rebuild the forward-tracker leg sample from capture + travel shadow forecasts,
and compare official vs travel model on the same contracts. Paper only."""
import json
from pathlib import Path
import numpy as np, pandas as pd
HERE = Path(__file__).resolve().parent
SEED, B = 20261223, 2000

def cb(d, col):
    g = d.groupby('game_id')[col].agg(['sum', 'count'])
    s, n = g['sum'].to_numpy(float), g['count'].to_numpy(float); k = len(s)
    rng = np.random.default_rng(SEED); idx = rng.integers(0, k, size=(B, k))
    bs = s[idx].sum(1) / n[idx].sum(1)
    return dict(mean=float(s.sum() / n.sum()), lo=float(np.quantile(bs, .025)), hi=float(np.quantile(bs, .975)))

def leg_metrics(d, p, a, y, label):
    d = d.copy()
    p, a, y = np.asarray(p, float), np.asarray(a, float), np.asarray(y, float)
    d['dB'] = (p - y) ** 2 - (a - y) ** 2
    pc, ac = np.clip(p, 1e-3, 1 - 1e-3), np.clip(a, 1e-3, 1 - 1e-3)
    d['dLL'] = -(y * np.log(pc) + (1 - y) * np.log(1 - pc)) + (y * np.log(ac) + (1 - y) * np.log(1 - ac))
    fee = np.ceil(0.07 * a * (1 - a) * 100 - 1e-12) / 100
    roi = float((y - a - fee).sum() / (a + fee).sum())
    return dict(label=label, n=int(len(d)), games=int(d.game_id.nunique()), days=int(d.ptd.nunique()) if 'ptd' in d else None,
                hit=float(y.mean()), mean_p=float(p.mean()), mean_ask=float(a.mean()), dB=cb(d, 'dB'), dLL=cb(d, 'dLL'), roi_pct=roi * 100)

out = {}
ft = pd.read_parquet('/tmp/ncaab_agd/ft_ncaab.parquet')
d = pd.read_parquet('/tmp/ncaab_agd/contracts_travel.parquet'); d['p_official'] = d['p_model'] if 'p_official' not in d else d['p_official']
d['ptd'] = d.pt_date
SER = {'moneyline': 'KXNCAAMBGAME', 'spread': 'KXNCAAMBSPREAD', 'total': 'KXNCAAMBTOTAL'}
ft['series'] = ft.market.map(SER)

# 1. FT headline now (current grading state)
rows = [leg_metrics(ft.assign(ptd=ft.tip_date), ft.cal_p, ft.ask, ft.y, 'FT cal_p vs side ask, all'),
         leg_metrics(ft.assign(ptd=ft.tip_date), ft.model_p, ft.ask, ft.y, 'FT model_p (travel raw) vs side ask, all'),
         leg_metrics(ft[ft.log_date == '2026-12-22'].assign(ptd=ft.tip_date), ft[ft.log_date == '2026-12-22'].cal_p, ft[ft.log_date == '2026-12-22'].ask, ft[ft.log_date == '2026-12-22'].y, 'FT cal_p Dec22 (log date)'),
         leg_metrics(ft[ft.tip_date == '2026-12-22'].assign(ptd=ft.tip_date), ft[ft.tip_date == '2026-12-22'].cal_p, ft[ft.tip_date == '2026-12-22'].ask, ft[ft.tip_date == '2026-12-22'].y, 'FT cal_p Dec22 (tip date)')]

# 2. Rebuild the FT leg set from capture: same ticker+side, capture last pre-tip quote, travel model
m = ft.merge(d[['ticker', 'p_travel', 'p_official', 'ya', 'yb', 'lag_min', 'two_sided', 'outcome', 'ptd', 'series']].rename(columns={'series': 'series_c'}),
             on='ticker', how='left')
m['side_ask_cap'] = np.where(m.side == 'yes', m.ya, 1 - m.yb)
m['side_y_cap'] = np.where(m.side == 'yes', m.outcome, 1 - m.outcome)
m['side_travel_logged'] = np.where(m.side == 'yes', m.p_travel, 1 - m.p_travel)
m['side_official'] = np.where(m.side == 'yes', m.p_official, 1 - m.p_official)
ok = m[m.p_travel.notna() & m.side_ask_cap.notna() & (m.side_ask_cap > 0) & (m.side_ask_cap < 1)].copy()
rows.append(leg_metrics(ok, ok.model_p, ok.ask, ok.y, 'FT legs, logged model_p/ask, capture-matched'))
rows.append(leg_metrics(ok, ok.side_travel_logged, ok.side_ask_cap, ok.side_y_cap, 'FT legs rebuilt: last-pretip travel shadow p, capture side ask'))
rows.append(leg_metrics(ok, ok.side_official, ok.side_ask_cap, ok.side_y_cap, 'FT legs rebuilt: official frozen p, capture side ask'))
fresh = ok[(ok.lag_min <= 60) & ok.two_sided]
rows.append(leg_metrics(fresh, fresh.side_travel_logged, fresh.side_ask_cap, fresh.side_y_cap, 'FT legs rebuilt, fresh<=60 two-sided: travel'))
rows.append(leg_metrics(fresh, fresh.side_official, fresh.side_ask_cap, fresh.side_y_cap, 'FT legs rebuilt, fresh<=60 two-sided: official'))

# 3. Contract-level (YES side, all strikes) fresh sample, official vs travel, full-game markets
fr = d[d.series.isin(['KXNCAAMBGAME', 'KXNCAAMBSPREAD', 'KXNCAAMBTOTAL']) & d.p_official.notna() & d.p_travel.notna()
       & (d.ya > 0) & (d.ya < 1) & d.two_sided & (d.lag_min <= 60)].copy()
for s_ in ['KXNCAAMBGAME', 'KXNCAAMBSPREAD', 'KXNCAAMBTOTAL', 'ALL3']:
    x = fr if s_ == 'ALL3' else fr[fr.series == s_]
    rows.append(leg_metrics(x, x.p_official, x.ya, x.outcome, f'contract YES fresh {s_}: official'))
    rows.append(leg_metrics(x, x.p_travel, x.ya, x.outcome, f'contract YES fresh {s_}: travel'))
    # model-favoured side >= 0.5 legs (leg view, all contracts)
    for nm, col in [('official', 'p_official'), ('travel', 'p_travel')]:
        side_yes = x[col] >= 0.5
        p = np.where(side_yes, x[col], 1 - x[col]); a = np.where(side_yes, x.ya, 1 - x.yb); y = np.where(side_yes, x.outcome, 1 - x.outcome)
        keep = (a > 0) & (a < 1)
        rows.append(leg_metrics(x[keep], p[keep], a[keep], y[keep], f'model-favoured side legs fresh {s_}: {nm}'))
out['rows'] = rows
for r in rows:
    f = lambda z: f"{z['mean']:+.5f} [{z['lo']:+.5f},{z['hi']:+.5f}]"
    print(f"{r['label']:<78} n={r['n']:6d} g={r['games']:4d} d={r['days']} hit={r['hit']:.4f} p={r['mean_p']:.4f} ask={r['mean_ask']:.4f} dB={f(r['dB'])} dLL={f(r['dLL'])} roi={r['roi_pct']:+.2f}%")
json.dump(out, open(HERE / 'results_leg_view.json', 'w'), indent=1, default=str)
