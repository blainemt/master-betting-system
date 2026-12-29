#!/usr/bin/env python3
"""Score research/ncaab/segments/PREREG_SEGMENTS.md: official model p vs real pre-tip Kalshi yes ask,
by experience bin and schedule type, on winner/spread/total. Paper only."""
import sys, json, glob
from pathlib import Path
import numpy as np, pandas as pd
ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'research/cbb'))
sys.path.insert(0, str(ROOT / 'research/ncaab/coaching_pace_look'))
from model import gt_probability
from score_look import cluster_boot, brier, ll, SEED, T0

games = pd.read_parquet(ROOT / 'data/cbb/games.parquet')
g = games.set_index('game_id')
parts = [pd.read_parquet(f, columns=['game_id', 'forecast_created_at', 'mean_margin', 'sd_margin', 'mean_total', 'sd_total'])
         for f in sorted(glob.glob(str(ROOT / 'research/ncaab/capture/forecasts/forecast_*.parquet')))]
F = pd.concat(parts)
F['created'] = pd.to_datetime(F.forecast_created_at, utc=True)
F['start'] = pd.to_datetime(F.game_id.map(g.start_utc), utc=True)
F = F[F.created < F.start].sort_values('created').groupby('game_id').tail(1)
F = F[['game_id', 'mean_margin', 'sd_margin', 'mean_total', 'sd_total']]

s = pd.read_parquet(ROOT / 'research/ncaab/capture/settled_last_pretip.parquet')
s['start'] = pd.to_datetime(s.game_id.map(g.start_utc), utc=True)
s['obs'] = pd.to_datetime(s.observed_at, utc=True)
s['lag_min'] = (s.start - s.obs).dt.total_seconds() / 60
s['ptdate'] = s.start.dt.tz_convert('America/Los_Angeles').dt.date.astype(str)
for c in ['ya', 'yb']:
    s[c] = pd.to_numeric(s[c], errors='coerce')
s = s[(s.start > T0) & (s.ya > 0) & (s.ya < 1) & (s.yb > 0) & (s.yb <= s.ya) & (s.lag_min <= 60)]
s = s[s.ptdate != '2026-12-14']
s = s.merge(F, on='game_id', how='left')
s = s[s.mean_margin.notna() & s.sd_margin.notna() & s.mean_total.notna() & s.sd_total.notna()]

feat = pd.read_parquet(ROOT / 'research/ncaab/capture/forecast_scratch/features.parquet',
                       columns=['game_id', 'min_games']).drop_duplicates('game_id')
s = s.merge(feat, on='game_id', how='left')
s = s.merge(games[['game_id', 'home_conference', 'away_conference']], on='game_id', how='left')
s['min_prior'] = s['min_games']  # addendum 1: season-to-date games
s['exp_bin'] = pd.cut(s.min_prior, [-1, 2, 5, 8, 999], labels=['0-2', '3-5', '6-8', '9+']).astype(object)
hc, ac = s.home_conference.notna(), s.away_conference.notna()
s['sched'] = np.select([hc & ac & (s.home_conference == s.away_conference),
                        hc & ac & (s.home_conference != s.away_conference),
                        hc ^ ac], ['CONF', 'NONCONF_D1', 'VS_NOND1'], default='BOTH_MISSING')

def probs(d, market):
    if market == 'spread':
        tm = np.where(d.side.values == 1, d.mean_margin.values, -d.mean_margin.values)
        return gt_probability(tm, d.sd_margin.values, d.strike.values)
    if market == 'winner':
        ph = gt_probability(d.mean_margin.values, d.sd_margin.values, 0, no_ties=True)
        return np.where(d.side.values == 1, ph, 1 - ph)
    return gt_probability(d.mean_total.values, d.sd_total.values, d.strike.values)

out = dict(prereg='research/ncaab/segments/PREREG_SEGMENTS.md', seed=SEED, boot=2000, cells=[], coverage={})
out['coverage']['exp_missing_games'] = int(s[s.exp_bin.isna()].game_id.nunique())
out['coverage']['both_conf_missing_games'] = int(s[s.sched == 'BOTH_MISSING'].game_id.nunique())
for market, series in [('winner', 'KXNCAAMBGAME'), ('spread', 'KXNCAAMBSPREAD'), ('total', 'KXNCAAMBTOTAL')]:
    d = s[s.series == series].copy()
    if market in ('spread', 'winner'):
        d = d[d.side.isin([1.0, -1.0])]
    if market == 'spread':
        d = d[d.strike.notna()]
    d['p_off'] = probs(d, market)
    y = d.outcome.values.astype(float)
    d['db'] = brier(d.p_off, y) - brier(d.ya.values, y)
    d['dl'] = ll(d.p_off, y) - ll(d.ya.values, y)
    groups = [('ALL', d)] + [(b, d[d.exp_bin == b]) for b in ['0-2', '3-5', '6-8', '9+']] + \
             [(k, d[d.sched == k]) for k in ['CONF', 'NONCONF_D1', 'VS_NOND1']]
    for name, x in groups:
        x = x.reset_index(drop=True)
        r = dict(segment=name, market=market, contracts=int(len(x)), games=int(x.game_id.nunique()),
                 n_days=int(x.ptdate.nunique()))
        if len(x):
            r.update(mean_ask=float(x.ya.mean()), hit=float(x.outcome.mean()),
                     ask_minus_hit=float(x.ya.mean() - x.outcome.mean()))
            for c in ['db', 'dl']:
                m, lo, hi = cluster_boot(x, c)
                r[c] = dict(mean=m, lo=lo, hi=hi)
            if name != 'ALL' and (r['games'] < 100 or r['n_days'] < 8):
                v = 'TOO SHORT'
            elif r['db']['hi'] < 0 and r['dl']['hi'] < 0:
                v = 'PASS'
            elif r['db']['lo'] > 0:
                v = 'FAIL'
            else:
                v = 'OPEN'
            r['verdict'] = v
        out['cells'].append(r)
json.dump(out, open(HERE / (sys.argv[1] if len(sys.argv) > 1 else 'results.json'), 'w'), indent=1, default=float)
print(json.dumps(out['coverage']))
for r in out['cells']:
    if 'db' in r:
        print(f"{r['market']:6s} {r['segment']:11s} n={r['contracts']:5d} g={r['games']:4d} d={r['n_days']:2d} "
              f"brier {r['db']['mean']:+.4f} [{r['db']['lo']:+.4f},{r['db']['hi']:+.4f}] "
              f"ll {r['dl']['mean']:+.4f} [{r['dl']['lo']:+.4f},{r['dl']['hi']:+.4f}] "
              f"ask-hit {r['ask_minus_hit']:+.3f} {r['verdict']}")
    else:
        print(r['market'], r['segment'], 'empty')
