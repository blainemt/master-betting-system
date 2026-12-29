#!/usr/bin/env python3
"""form_l3 (spread, winner primary; total secondary) and fatigue_travel (spread, winner companion of rest)
vs real pre-tip Kalshi asks. Same code path and custody as score_factor_looks.py; only the factor frame and
the factor list differ. Paper only.
"""
"""Sealed looks for the other preregistered NCAAB factors vs real pre-tip Kalshi asks.
Implements research/ncaab/PREREG_FACTORS_VS_KALSHI_ASK.md. Paper only.

Factors scored here: fatigue_rest (spread primary, winner separate), coaching_blowout_rest
(spread and total), coaching_foul_tendency (total), matchup_three (total).
Scores form_l3 and fatigue_travel from factor_frame_form_travel.parquet (see build_form_travel.py).
Same custody as the coaching_pace look: last pre-tip quote 0 < bid <= ask < 1, observed <= 60 min
before tip, tip after T0, pre-tip official forecast snapshot, finite factor.
Coefficient: actual = a + b*official_mean + c*factor on 2024-26 finals (official calibrated mean,
as in the Nov 30 study the prereg refers to). adj_mean = a + b*custody official mean + c*factor.
"""
import sys, json, glob
from pathlib import Path
import numpy as np, pandas as pd
ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'research/cbb'))
sys.path.insert(0, str(ROOT / 'research/cbb_alt_coeffs_2026-11-30'))
sys.path.insert(0, str(ROOT / 'research/cbb_track_2026-11-30'))
sys.path.insert(0, str(HERE))
from model import gt_probability
import test_alt_coeffs as T
from fit_eval import rest_flags
from score_look import cluster_boot, brier, ll, SEED, BOOT, T0

fr = pd.read_parquet(HERE / 'factor_frame_form_travel.parquet')
games = pd.read_parquet(ROOT / 'data/cbb/games.parquet')
rest = rest_flags(games[games.season >= 2024][['game_id', 'start_utc', 'home_id', 'away_id']].assign(start_utc=lambda d: pd.to_datetime(d.start_utc, utc=True)))
fr = fr.merge(rest, on='game_id', how='left')
fr['fatigue_rest'] = np.where(fr.home_rest_days.notna() & fr.away_rest_days.notna(),
                              fr.home_rest_days.clip(upper=30) - fr.away_rest_days.clip(upper=30), np.nan)
# verify rest against frozen frame
frozen = pd.read_parquet(ROOT / 'research/cbb_alt_coeffs_2026-11-30/factor_frame.parquet', columns=['game_id', 'fatigue_rest'])
j = frozen.merge(fr[['game_id', 'fatigue_rest']], on='game_id', suffixes=('_f', '_n'))
rest_bad = int(((j.fatigue_rest_f.isna() != j.fatigue_rest_n.isna()) | ((j.fatigue_rest_f - j.fatigue_rest_n).abs() > 1e-9)).sum())

cal = T.load_calibrated()[['game_id', 'mean_margin', 'mean_total']]
fr = fr.drop(columns=[c for c in ['mean_margin', 'mean_total'] if c in fr.columns]).merge(cal, on='game_id', how='left')

def fit(col, target, mean):
    t = fr[(fr.season >= 2024) & (fr.season <= 2026) & fr.final.astype(bool) & (fr.margin != 0)]
    t = t[np.isfinite(t[target]) & np.isfinite(t[mean]) & np.isfinite(t[col])]
    X = np.column_stack([np.ones(len(t)), t[mean].values, t[col].values])
    beta, *_ = np.linalg.lstsq(X, t[target].values, rcond=None)
    return dict(a=float(beta[0]), b=float(beta[1]), c=float(beta[2]), n=int(len(t)))

# custody forecasts
g = games.set_index('game_id')
parts = [pd.read_parquet(f, columns=['game_id', 'forecast_created_at', 'raw_margin', 'mean_margin', 'sd_margin', 'raw_total', 'mean_total', 'sd_total'])
         for f in sorted(glob.glob(str(ROOT / 'research/ncaab/capture/forecasts/forecast_*.parquet')))]
F = pd.concat(parts)
F['created'] = pd.to_datetime(F.forecast_created_at, utc=True)
F['start'] = pd.to_datetime(F.game_id.map(g.start_utc), utc=True)
F = F[F.created < F.start].sort_values('created').groupby('game_id').tail(1)
F = F[['game_id', 'raw_margin', 'mean_margin', 'sd_margin', 'raw_total', 'mean_total', 'sd_total']].rename(columns={'raw_margin': 'fc_raw_margin', 'raw_total': 'fc_raw_total'})

s = pd.read_parquet(ROOT / 'research/ncaab/capture/settled_last_pretip.parquet')
s['start'] = pd.to_datetime(s.game_id.map(g.start_utc), utc=True)
s['obs'] = pd.to_datetime(s.observed_at, utc=True)
s['lag_min'] = (s.start - s.obs).dt.total_seconds() / 60
s['ptdate'] = s.start.dt.tz_convert('America/Los_Angeles').dt.date.astype(str)
for c in ['ya', 'yb']:
    s[c] = pd.to_numeric(s[c], errors='coerce')
s = s[(s.start > T0) & (s.ya > 0) & (s.ya < 1) & (s.yb > 0) & (s.yb <= s.ya) & (s.lag_min <= 60)]
s = s.merge(F, on='game_id', how='left').merge(
    fr[['game_id', 'fatigue_rest', 'coaching_blowout_rest_margin', 'coaching_blowout_rest_total', 'coaching_foul_tendency', 'matchup_three', 'form_l3', 'fatigue_travel']], on='game_id', how='left')

def probs(d, market, mean_margin, mean_total, sd_m, sd_t):
    if market == 'spread':
        # YES = the named team wins by more than strike. Home: P(home margin > k).
        # Away: P(-home margin > k) = gt(-mean, sd, k). (Using -k for the away side was a bug, fixed before any spread verdict was recorded.)
        team_mean = np.where(d.side.values == 1, mean_margin, -np.asarray(mean_margin))
        return gt_probability(team_mean, sd_m, d.strike.values)
    if market == 'winner':
        ph = gt_probability(mean_margin, sd_m, 0, no_ties=True)
        return np.where(d.side.values == 1, ph, 1 - ph)
    if market == 'total':
        return gt_probability(mean_total, sd_t, d.strike.values)
    raise ValueError(market)

def score(col, market, target, mean_kind):
    series = {'spread': 'KXNCAAMBSPREAD', 'winner': 'KXNCAAMBGAME', 'total': 'KXNCAAMBTOTAL'}[market]
    coef = fit(col, target, 'mean_margin' if mean_kind == 'margin' else 'mean_total')
    d = s[s.series == series].copy()
    n0 = len(d)
    d = d[d.mean_margin.notna() & d.sd_margin.notna() & d[col].notna()]
    if market in ('spread', 'winner'):
        d = d[d.side.isin([1.0, -1.0])]
    if market == 'spread':
        d = d[d.strike.notna()]
    if mean_kind == 'margin':
        adj_m = coef['a'] + coef['b'] * d.mean_margin.values + coef['c'] * d[col].values
        adj_t = d.mean_total.values
    else:
        adj_t = coef['a'] + coef['b'] * d.mean_total.values + coef['c'] * d[col].values
        adj_m = d.mean_margin.values
    d['p_adj'] = probs(d, market, adj_m, adj_t, d.sd_margin.values, d.sd_total.values)
    d['p_off'] = probs(d, market, d.mean_margin.values, d.mean_total.values, d.sd_margin.values, d.sd_total.values)
    y = d.outcome.values.astype(float)
    d['d_brier_ask'] = brier(d.p_adj, y) - brier(d.ya.values, y)
    d['d_ll_ask'] = ll(d.p_adj, y) - ll(d.ya.values, y)
    d['d_brier_off'] = brier(d.p_adj, y) - brier(d.p_off, y)
    d['d_ll_off'] = ll(d.p_adj, y) - ll(d.p_off, y)
    r = dict(factor=col, market=market, coef=coef, contracts=int(len(d)), games=int(d.game_id.nunique()),
             n_days=int(d.ptdate.nunique()), pt_dates=sorted(d.ptdate.unique().tolist()), fresh_rows_before_factor=int(n0),
             mean_ask=float(d.ya.mean()), hit=float(d.outcome.mean()))
    for c in ['d_brier_ask', 'd_ll_ask', 'd_brier_off', 'd_ll_off']:
        m, lo, hi = cluster_boot(d, c)
        r[c] = dict(mean=m, lo=lo, hi=hi)
    # vs-actuals slope: residual of official custody mean vs factor, unique games
    u = d.drop_duplicates('game_id')
    if mean_kind == 'margin':
        act = (g.home_score - g.away_score).reindex(u.game_id).values; resid = act - u.mean_margin.values
    else:
        act = (g.home_score + g.away_score).reindex(u.game_id).values; resid = act - u.fc_raw_total.values
    x = u[col].values
    ok = np.isfinite(resid) & np.isfinite(x)
    rng = np.random.default_rng(SEED); ii = np.where(ok)[0]; bs = []
    for _ in range(BOOT):
        p = rng.choice(ii, size=len(ii), replace=True)
        if np.unique(x[p]).size > 1:
            bs.append(np.polyfit(x[p], resid[p], 1)[0])
    r['vs_actuals_slope'] = dict(slope=float(np.polyfit(x[ok], resid[ok], 1)[0]), lo=float(np.percentile(bs, 2.5)), hi=float(np.percentile(bs, 97.5)), games=int(ok.sum()),
                                 note='margin residual = actual home margin - custody mean_margin' if mean_kind == 'margin' else 'total residual = actual total - custody raw_total')
    b, l = r['d_brier_ask'], r['d_ll_ask']
    if r['n_days'] < 14: v = 'NOT TRIGGERED'
    elif b['hi'] < 0 and l['hi'] < 0: v = 'PASS'
    elif b['lo'] > 0: v = 'FAIL'
    else: v = 'OPEN'
    r['verdict'] = v
    return r

out = dict(rest_reproduction_bad=rest_bad, rest_reproduction_n=int(len(j)), results=[])
for col, market, target, mk in [
    ('fatigue_rest', 'spread', 'margin', 'margin'),  # reproduction check vs recorded look
    ('form_l3', 'spread', 'margin', 'margin'),
    ('form_l3', 'winner', 'margin', 'margin'),
    ('form_l3', 'total', 'total_points', 'total'),
    ('fatigue_travel', 'spread', 'margin', 'margin'),
    ('fatigue_travel', 'winner', 'margin', 'margin'),
]:
    out['results'].append(score(col, market, target, mk))
(HERE / 'form_travel_results.json').write_text(json.dumps(out, indent=1, default=str))
print('rest reproduction bad', rest_bad, 'of', len(j))
for r in out['results']:
    print(f"{r['factor']:30s} {r['market']:7s} n={r['contracts']} games={r['games']} days={r['n_days']} c={r['coef']['c']:.4f} "
          f"dBrier_ask={r['d_brier_ask']['mean']:+.4f} [{r['d_brier_ask']['lo']:+.4f},{r['d_brier_ask']['hi']:+.4f}] "
          f"dLL_ask={r['d_ll_ask']['mean']:+.4f} [{r['d_ll_ask']['lo']:+.4f},{r['d_ll_ask']['hi']:+.4f}] "
          f"dBrier_off={r['d_brier_off']['mean']:+.4f} [{r['d_brier_off']['lo']:+.4f},{r['d_brier_off']['hi']:+.4f}] "
          f"slope={r['vs_actuals_slope']['slope']:+.4f} [{r['vs_actuals_slope']['lo']:+.4f},{r['vs_actuals_slope']['hi']:+.4f}] {r['verdict']}")
