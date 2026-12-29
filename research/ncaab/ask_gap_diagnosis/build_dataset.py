#!/usr/bin/env python3
"""Build YES-side contract table: settled pre-tip Kalshi quotes + latest frozen pre-tip forecast + official model p.
Paper only. Reads inputs read-only; writes research/ncaab/ask_gap_diagnosis/contracts.parquet."""
import glob, json, sys
from pathlib import Path
import numpy as np, pandas as pd
ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'research/cbb'))
from model import gt_probability

g = pd.read_parquet(ROOT / 'data/cbb/games.parquet')
s = pd.read_parquet(ROOT / 'research/ncaab/capture/settled_last_pretip.parquet')
for c in ['ya', 'yb', 'na', 'nb']:
    s[c] = pd.to_numeric(s[c], errors='coerce')
cols = ['game_id', 'season', 'start_utc', 'neutral', 'final', 'home_conference', 'away_conference',
        'home_score', 'away_score', 'home_h1', 'away_h1']
s = s.merge(g[cols], on='game_id', how='left')
s['start'] = pd.to_datetime(s.start_utc, utc=True)
s['obs'] = pd.to_datetime(s.observed_at, utc=True)
s['lag_min'] = (s.start - s.obs).dt.total_seconds() / 60
s['pt_date'] = s.start.dt.tz_convert('America/Los_Angeles').dt.strftime('%Y-%m-%d')
s['tip_hour_pt'] = s.start.dt.tz_convert('America/Los_Angeles').dt.hour

fc_cols = ['game_id', 'forecast_created_at', 'min_games', 'raw_margin', 'raw_total', 'mean_margin', 'sd_margin',
           'mean_total', 'sd_total', 'mean_h1_margin', 'sd_h1_margin', 'mean_h1_total', 'sd_h1_total',
           'p_home_h1_win', 'p_away_h1_win', 'p_h1_tie']
fs = sorted(glob.glob(str(ROOT / 'research/ncaab/capture/forecasts/forecast_*.parquet')))
fc = pd.concat([pd.read_parquet(f, columns=fc_cols) for f in fs], ignore_index=True)
fc['fc_at'] = pd.to_datetime(fc.forecast_created_at, utc=True)
fc = fc.merge(g[['game_id', 'start_utc']], on='game_id', how='left')
fc['st'] = pd.to_datetime(fc.start_utc, utc=True)
fc = fc[fc.fc_at < fc.st].sort_values('fc_at').groupby('game_id', as_index=False).last()
s = s.merge(fc.drop(columns=['start_utc', 'st']), on='game_id', how='left')
s['fc_age_min'] = (s.start - s.fc_at).dt.total_seconds() / 60

# team-total residual params on 2024-2026 finals, official calibrator (same as production)
cal = json.loads((ROOT / 'data/cbb/production_calibration.json').read_text())
feat = pd.read_parquet(ROOT / 'research/ncaab/capture/forecast_scratch/features.parquet')
tr = feat[feat.season.isin([2024, 2025, 2026]) & feat.final.astype(bool) & feat.home_score.notna()].copy()
tt = {}
for grp, sub in [('early', tr[tr.min_games < 5]), ('regular', tr[tr.min_games >= 5])]:
    mm = cal['targets']['margin']['intercept'] + cal['targets']['margin']['slope'] * sub.raw_margin
    mt = cal['targets']['total']['intercept'] + cal['targets']['total']['slope'] * sub.raw_total
    em = (sub.home_score - sub.away_score) - mm
    et = (sub.home_score + sub.away_score) - mt
    tt[grp] = dict(n=int(len(sub)), sd_m=float(em.std()), sd_t=float(et.std()), cov=float(np.cov(em, et)[0, 1]))
print('teamtotal params', json.dumps(tt))
json.dump(tt, open(HERE / 'teamtotal_params.json', 'w'), indent=1)

p = np.full(len(s), np.nan)
ser = s.series.values
side = s.side.values

def put(mask, vals):
    p[mask] = vals

m = ser == 'KXNCAAMBGAME'
ph = gt_probability(s.mean_margin.values, s.sd_margin.values, 0, no_ties=True)
put(m, np.where(side[m] == 1, ph[m], 1 - ph[m]))
m = ser == 'KXNCAAMBSPREAD'
put(m, gt_probability(side[m] * s.mean_margin.values[m], s.sd_margin.values[m], s.strike.values[m]))
m = ser == 'KXNCAAMBTOTAL'
put(m, gt_probability(s.mean_total.values[m], s.sd_total.values[m], s.strike.values[m]))
m1 = ser == 'KXNCAAMB1H'
tie = m1 & s.ticker.str.endswith('-TIE').values
put(tie, s.p_h1_tie.values[tie])
put(m1 & ~tie & (side == 1), s.p_home_h1_win.values[m1 & ~tie & (side == 1)])
put(m1 & ~tie & (side == -1), s.p_away_h1_win.values[m1 & ~tie & (side == -1)])
m = ser == 'KXNCAAMB1HSPREAD'
put(m, gt_probability(side[m] * s.mean_h1_margin.values[m], s.sd_h1_margin.values[m], s.strike.values[m], no_ties=False))
m = ser == 'KXNCAAMB1HTOTAL'
put(m, gt_probability(s.mean_h1_total.values[m], s.sd_h1_total.values[m], s.strike.values[m], no_ties=False))
m = ser == 'KXNCAAMBTEAMTOTAL'
grp = np.where(s.min_games.values < 5, 'early', 'regular')
mean_team = 0.5 * (s.mean_total.values + side * s.mean_margin.values)
sd_m = np.array([tt[x]['sd_m'] for x in grp]); sd_t = np.array([tt[x]['sd_t'] for x in grp]); cov = np.array([tt[x]['cov'] for x in grp])
sd_team = np.sqrt(np.maximum(0.25 * (sd_t ** 2 + sd_m ** 2 + 2 * side * cov), 1e-6))
put(m, gt_probability(mean_team[m], sd_team[m], s.strike.values[m], no_ties=False))
s['p_model'] = p
s['mid'] = (s.ya + s.yb) / 2
s['two_sided'] = (s.yb > 0) & (s.yb <= s.ya)
s['ask_ok'] = (s.ya > 0) & (s.ya < 1)
s.to_parquet(HERE / 'contracts.parquet', index=False)
print('rows', len(s), 'games', s.game_id.nunique(), 'no forecast', int(s.mean_margin.isna().sum()),
      'no p', int(s.p_model.isna().sum()))
print(s.groupby('series').agg(n=('ticker', 'size'), nop=('p_model', lambda x: int(x.isna().sum()))).to_string())
