"""W1h (PREREG v1.4): NFL windy-game unders using ARCHIVED forecasts (Open-Meteo Previous-Runs day-1 = ~24 h lead; Historical-Forecast = short lead)
instead of wind measured at kickoff. Free APIs, cached in data/w1h_wind.parquet. Grades unders/overs at nflverse closing total + odds."""
import pandas as pd, numpy as np, json, os, sys, math, time, datetime as dt
from zoneinfo import ZoneInfo
sys.path.insert(0, '/workspace/master-betting'); from nfl_factors.venues import V
from common_oe import get, HERE
ET = ZoneInfo('America/New_York'); UTC = dt.timezone.utc
TEAM = {'ARI': 'PHO', 'GB': 'GNB', 'KC': 'KAN', 'LV': 'VEG', 'NE': 'BOS', 'NO': 'NOR', 'NYG': 'NYC', 'NYJ': 'NYC', 'SF': 'SFO', 'TB': 'TAM', 'TEN': 'NAS', 'LA': 'LAX', 'LAC': 'LAX', 'WAS': 'WAS', 'OAK': 'OAK'}
g = pd.read_parquet('/workspace/master-betting/research/historical_trends/data/games_nfl.parquet')
g = g[(g.season >= 2021) & g.roof.isin(['outdoors', 'open']) & (g.neutral == 0) & g.total.notna() & g.hs.notna()].copy()
g['ko'] = [dt.datetime.fromisoformat(f'{d:%Y-%m-%d}T{t if isinstance(t, str) and ":" in t else "13:00"}').replace(tzinfo=ET).astimezone(UTC) for d, t in zip(g.date, g.gametime)]
g['vk'] = g.home.map(lambda h: TEAM.get(h, h)); g = g[g.vk.isin(V.keys())]
cache = os.path.join(HERE, 'data', 'w1h_wind.parquet'); have = pd.read_parquet(cache) if os.path.exists(cache) else pd.DataFrame(columns=['gid'])
rows = have.to_dict('records'); done = set(have.gid)
for r in g.itertuples():
    if r.gid in done: continue
    lat, lon, _ = V[r.vk]; d0 = r.ko.strftime('%Y-%m-%d'); d1 = (r.ko + dt.timedelta(hours=4)).strftime('%Y-%m-%d'); out = dict(gid=r.gid)
    for name, url, var in [('w24', 'https://previous-runs-api.open-meteo.com/v1/forecast', 'wind_speed_10m_previous_day1'),
                           ('wshort', 'https://historical-forecast-api.open-meteo.com/v1/forecast', 'wind_speed_10m')]:
        try:
            js = get(f'{url}?latitude={lat}&longitude={lon}&start_date={d0}&end_date={d1}&hourly={var}&wind_speed_unit=mph&timezone=GMT')
            tt = [dt.datetime.fromisoformat(x).replace(tzinfo=UTC) for x in js['hourly']['time']]; vv = js['hourly'][var]
            k0 = r.ko.replace(minute=0); xs = [v for t, v in zip(tt, vv) if v is not None and k0 <= t < k0 + dt.timedelta(hours=3)]
            out[name] = sum(xs) / len(xs) if xs else None
        except Exception as e: out[name] = None
        time.sleep(0.15)
    rows.append(out)
    if len(rows) % 100 == 0: pd.DataFrame(rows).to_parquet(cache, index=False)
w = pd.DataFrame(rows); w.to_parquet(cache, index=False)
d = g.merge(w, on='gid'); d['pts'] = d.hs + d.as_
def payout(odds): return np.where(odds < 0, 100 / -odds, odds / 100)
d['uo'] = d.under_odds.fillna(-110); d['oo'] = d.over_odds.fillna(-110)
d['under_res'] = np.sign(d.total - d.pts); d['over_res'] = -d.under_res
d['era'] = np.where(d.season <= 2024, 'PRIMARY', np.where(d.season == 2025, 'OOS_2025', 'HOLDOUT_2026'))
def grade(x, side):
    res = x[f'{side}_res']; pay = payout(x['uo' if side == 'under' else 'oo'])
    pnl = np.where(res > 0, pay, np.where(res < 0, -1, 0)); n = int((res != 0).sum()); wins = int((res > 0).sum())
    be = float(np.mean(1 / (1 + pay))) if len(x) else 0.5
    p = 0.5 * math.erfc((wins - n * be) / math.sqrt(max(n * be * (1 - be), 1e-9)) / math.sqrt(2)) if n else 1.0
    return dict(n=n, wins=wins, win_pct=round(100 * wins / n, 1) if n else None, roi_pct=round(100 * pnl.sum() / max(len(x), 1), 1), p_one_sided=p)
out = []
for wv in ['w24', 'wshort', 'wind']:
    for band, f in [('windy>=10', lambda s: s >= 10), ('calm<6', lambda s: s < 6), ('10-15', lambda s: (s >= 10) & (s < 15)), ('15+', lambda s: s >= 15)]:
        for era in ['PRIMARY', 'OOS_2025', 'HOLDOUT_2026']:
            x = d[(d.era == era) & d[wv].notna() & f(d[wv])]
            for side in ['under', 'over']:
                out.append(dict(wind_source=wv, band=band, era=era, side=side, **grade(x, side)))
o = pd.DataFrame(out)
prim = o[(o.band == 'windy>=10') & (o.era == 'PRIMARY') & (o.side == 'under') & o.wind_source.isin(['w24', 'wshort'])]
pv = prim.p_one_sided.values; q = np.minimum(1, pv * 2 / (np.argsort(np.argsort(pv)) + 1)); o.loc[prim.index, 'q_bh'] = q
o.to_csv(os.path.join(HERE, 'results', 'w1h_results.csv'), index=False)
cov = d[['w24', 'wshort', 'wind']].notna().groupby(d.era).sum()
rel = d.dropna(subset=['w24', 'wind']); fit = np.polyfit(rel.w24, rel.pts - rel.total, 1) if len(rel) > 30 else None
summ = dict(coverage=cov.to_dict(), corr_w24_vs_measured=float(rel[['w24', 'wind']].corr().iloc[0, 1]) if len(rel) > 30 else None,
            pts_minus_close_per_mph_w24=None if fit is None else round(float(fit[0]), 3))
json.dump(summ, open(os.path.join(HERE, 'results', 'w1h_summary.json'), 'w'), indent=1)
print(json.dumps(summ, indent=1)); print(o[o.band.isin(['windy>=10', 'calm<6'])].to_string())
