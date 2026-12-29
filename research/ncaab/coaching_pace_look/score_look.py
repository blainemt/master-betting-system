#!/usr/bin/env python3
"""Sealed look: coaching_pace on Kalshi NCAAB total contracts vs real pre-tip yes asks.
Implements research/ncaab/PREREG_COACHING_PACE_TOTAL_ALTS.md exactly. Paper only.

Sample (primary): settled KXNCAAMBTOTAL contracts (research/ncaab/capture/settled_last_pretip.parquet),
last pre-tip quote with 0 < yes_bid <= yes_ask < 1, quote observed <= 60 min before tip (the "clean"
custody rule used by every loop that counted dates toward the 14-date trigger), game tip after T0
(2026-11-29 00:25:44 PT), a pre-tip official forecast snapshot (custody of official raw_total / sd_total),
and finite coaching_pace. Sensitivity (labeled, not the verdict): same but no 60-min freshness rule.
"""
import sys, json, glob, os
from pathlib import Path
import numpy as np, pandas as pd
ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'research/cbb'))
from model import gt_probability
HERE = Path(__file__).resolve().parent
SEED, BOOT = 20261201, 2000
T0 = pd.Timestamp('2026-11-29 00:25:44', tz='America/Los_Angeles').tz_convert('UTC')

def fit_abc(y, m, f):
    X = np.column_stack([np.ones(len(y)), m, f])
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    return beta

def brier(p, y): return (p - y) ** 2
def ll(p, y):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))

def cluster_boot(df, col, seed=SEED, n=BOOT):
    games = df.game_id.unique()
    idx = {g: np.where(df.game_id.values == g)[0] for g in games}
    vals = df[col].values
    rng = np.random.default_rng(seed)
    out = np.empty(n)
    for i in range(n):
        pick = rng.choice(games, size=len(games), replace=True)
        rows = np.concatenate([idx[g] for g in pick])
        out[i] = vals[rows].mean()
    return float(vals.mean()), float(np.percentile(out, 2.5)), float(np.percentile(out, 97.5))

def main():
    # ---- coefficient: fit on 2024-26 finals only ----
    fr = pd.read_parquet(HERE / 'factor_frame_ext.parquet')
    feats = pd.read_parquet(ROOT / 'data/cbb/features.parquet', columns=['game_id', 'raw_total'])
    fr = fr.merge(feats, on='game_id', how='left')
    tr = fr[(fr.season >= 2024) & (fr.season <= 2026) & fr.final.astype(bool)].copy()
    tr['actual_total'] = pd.to_numeric(tr.home_score) + pd.to_numeric(tr.away_score)
    tr = tr[np.isfinite(tr.actual_total) & np.isfinite(tr.raw_total) & np.isfinite(tr.coaching_pace)]
    beta = fit_abc(tr.actual_total.values, tr.raw_total.values, tr.coaching_pace.values)
    coef = dict(a=float(beta[0]), b=float(beta[1]), c=float(beta[2]), n=int(len(tr)))

    # ---- official pre-tip forecast custody: last snapshot strictly before tip ----
    g = pd.read_parquet(ROOT / 'data/cbb/games.parquet', columns=['game_id', 'start_utc']).set_index('game_id')
    parts = []
    for f in sorted(glob.glob(str(ROOT / 'research/ncaab/capture/forecasts/forecast_*.parquet'))):
        d = pd.read_parquet(f, columns=['game_id', 'forecast_created_at', 'raw_total', 'mean_total', 'sd_total'])
        parts.append(d)
    F = pd.concat(parts)
    F['created'] = pd.to_datetime(F.forecast_created_at, utc=True)
    F['start'] = pd.to_datetime(F.game_id.map(g.start_utc), utc=True)
    F = F[F.created < F.start].sort_values('created').groupby('game_id').tail(1)
    F = F[['game_id', 'created', 'raw_total', 'mean_total', 'sd_total']].rename(columns={'created': 'forecast_created', 'raw_total': 'fc_raw_total'})

    s = pd.read_parquet(ROOT / 'research/ncaab/capture/settled_last_pretip.parquet')
    s['start'] = pd.to_datetime(s.game_id.map(g.start_utc), utc=True)
    s['obs'] = pd.to_datetime(s.observed_at, utc=True)
    s['lag_min'] = (s.start - s.obs).dt.total_seconds() / 60
    s['ptdate'] = s.start.dt.tz_convert('America/Los_Angeles').dt.date.astype(str)
    for c in ['ya', 'yb']:
        s[c] = pd.to_numeric(s[c], errors='coerce')
    base = s[(s.series == 'KXNCAAMBTOTAL') & (s.start > T0)].copy()
    base = base[(base.ya > 0) & (base.ya < 1) & (base.yb > 0) & (base.yb <= base.ya)]
    base = base.merge(F, on='game_id', how='left').merge(fr[['game_id', 'coaching_pace']], on='game_id', how='left')

    def prepare(df):
        d = df[df.fc_raw_total.notna() & df.sd_total.notna() & df.coaching_pace.notna() & df.strike.notna()].copy()
        d['adj_mean'] = coef['a'] + coef['b'] * d.fc_raw_total + coef['c'] * d.coaching_pace
        d['p_adj'] = gt_probability(d.adj_mean.values, d.sd_total.values, d.strike.values)
        d['p_off'] = gt_probability(d.mean_total.values, d.sd_total.values, d.strike.values)
        y = d.outcome.values.astype(float)
        d['d_brier_ask'] = brier(d.p_adj, y) - brier(d.ya, y)
        d['d_ll_ask'] = ll(d.p_adj, y) - ll(d.ya, y)
        d['d_brier_off'] = brier(d.p_adj, y) - brier(d.p_off, y)
        d['d_ll_off'] = ll(d.p_adj, y) - ll(d.p_off, y)
        d['d_brier_off_ask'] = brier(d.p_off, y) - brier(d.ya, y)
        d['d_ll_off_ask'] = ll(d.p_off, y) - ll(d.ya, y)
        # fee ROI at recorded ask, descriptive: buy YES if p_adj > ask + fee; buy NO if (1-p_adj) > no_ask + fee
        fee = lambda a: np.ceil(np.round(0.07 * a * (1 - a) * 100, 6)) / 100
        na = pd.to_numeric(d.na, errors='coerce').values
        pnl, nbet = [], 0
        for pa, ya, na_, yy in zip(d.p_adj.values, d.ya.values, na, y):
            if pa > ya + fee(ya):
                pnl.append(yy - ya - fee(ya)); nbet += 1
            elif np.isfinite(na_) and 0 < na_ < 1 and (1 - pa) > na_ + fee(na_):
                pnl.append((1 - yy) - na_ - fee(na_)); nbet += 1
        d.attrs['roi'] = dict(bets=nbet, pnl_per_contract=float(np.mean(pnl)) if pnl else None,
                              stake_sum=None)
        return d

    def summarize(d, label):
        r = dict(label=label, contracts=int(len(d)), games=int(d.game_id.nunique()),
                 pt_dates=sorted(d.ptdate.unique().tolist()), n_days=int(d.ptdate.nunique()),
                 mean_ask=float(d.ya.mean()), hit=float(d.outcome.mean()),
                 median_quote_lag_min=float(d.lag_min.median()))
        for col in ['d_brier_ask', 'd_ll_ask', 'd_brier_off', 'd_ll_off', 'd_brier_off_ask', 'd_ll_off_ask']:
            m, lo, hi = cluster_boot(d, col)
            r[col] = dict(mean=m, lo=lo, hi=hi)
        # descriptive vs-actuals slope on unique games
        u = d.drop_duplicates('game_id')
        gg = pd.read_parquet(ROOT / 'data/cbb/games.parquet', columns=['game_id', 'home_score', 'away_score']).set_index('game_id')
        act = (gg.home_score + gg.away_score).reindex(u.game_id).values
        resid = act - u.fc_raw_total.values
        x = u.coaching_pace.values
        ok = np.isfinite(resid) & np.isfinite(x)
        slope = float(np.polyfit(x[ok], resid[ok], 1)[0])
        rng = np.random.default_rng(SEED); bs = []
        ii = np.where(ok)[0]
        for _ in range(BOOT):
            p = rng.choice(ii, size=len(ii), replace=True)
            bs.append(np.polyfit(x[p], resid[p], 1)[0])
        r['vs_actuals_slope'] = dict(slope=slope, lo=float(np.percentile(bs, 2.5)), hi=float(np.percentile(bs, 97.5)), games=int(ok.sum()))
        # alt vs main: distance of strike from the game's median offered strike
        d = d.copy()
        d['med_strike'] = d.groupby('game_id').strike.transform('median')
        d['dist'] = (d.strike - d.med_strike).abs()
        alt = d[d.dist >= 3]
        if alt.game_id.nunique() >= 20:
            m, lo, hi = cluster_boot(alt, 'd_brier_ask'); r['alt_ge3_from_median_brier'] = dict(mean=m, lo=lo, hi=hi, contracts=int(len(alt)), games=int(alt.game_id.nunique()))
        r['roi_desc'] = d.attrs['roi']
        by = d.groupby('ptdate').agg(n=('ticker', 'size'), games=('game_id', 'nunique'), d_brier_ask=('d_brier_ask', 'mean')).round(4)
        r['by_date'] = {k: dict(n=int(v.n), games=int(v.games), d_brier_ask=float(v.d_brier_ask)) for k, v in by.iterrows()}
        return r

    fresh = base[base.lag_min <= 60]
    prim = prepare(fresh)
    sens = prepare(base)
    res = dict(coef=coef, primary=summarize(prim, 'fresh pre-tip asks (lag<=60 min)'),
               sensitivity_all_pretip=summarize(sens, 'all pre-tip asks incl. stale Dec 14 (sensitivity only)'),
               excluded=dict(base_rows=int(len(base)), fresh_rows=int(len(fresh)),
                             fresh_missing_forecast=int(fresh.fc_raw_total.isna().sum()),
                             fresh_missing_pace=int(fresh.coaching_pace.isna().sum())))
    P = res['primary']
    b, l = P['d_brier_ask'], P['d_ll_ask']
    if P['n_days'] < 14:
        v = 'NOT TRIGGERED'
    elif b['hi'] < 0 and l['hi'] < 0:
        v = 'PASS'
    elif b['lo'] > 0:
        v = 'FAIL'
    else:
        v = 'OPEN'
    res['verdict'] = v
    (HERE / 'results.json').write_text(json.dumps(res, indent=1, default=str))
    prim.to_parquet(HERE / 'primary_rows.parquet', index=False)
    print(json.dumps(res, indent=1, default=str))


if __name__ == '__main__':
    main()
