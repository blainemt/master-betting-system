"""Season walk-forward calibration, paired closing benchmarks and reliability.

2024 predictions develop/calibrate 2025; 2024+25 calibrate 2026. 2023 is warmup.
No closing odds enter ratings, mean calibration, variance calibration or forecasts.
"""
import json

import numpy as np
import pandas as pd

from model import apply_calibrator, fit_calibrator, gt_probability, eq_probability
from storage import DATA, HERE, now, save_json


def implied(odds):
    a = np.asarray(odds, dtype=float)
    return np.where(a < 0, -a, 100) / np.where(a < 0, 100-a, 100+a)


def paired_fair(a, b):
    ia, ib = implied(a), implied(b)
    valid = np.isfinite(ia) & np.isfinite(ib) & (np.abs(a) >= 100) & (np.abs(b) >= 100)
    return np.where(valid, ia / (ia + ib), np.nan)


def score_metrics(p, y):
    p, y = np.asarray(p, float), np.asarray(y, float)
    ok = np.isfinite(p) & np.isfinite(y)
    p, y = np.clip(p[ok], 1e-6, 1 - 1e-6), y[ok]
    if len(p) == 0:
        return dict(n=0, brier=None, log_loss=None, mean_p=None, hit_rate=None)
    return dict(n=len(p), brier=float(np.mean((p - y) ** 2)),
                log_loss=float(-np.mean(y * np.log(p) + (1-y) * np.log1p(-p))),
                mean_p=float(np.mean(p)), hit_rate=float(np.mean(y)))


def mean_ci(values, seed=20261103):
    values = np.asarray(values, dtype=float)
    if len(values) < 2:
        return [None, None]
    rng = np.random.default_rng(seed)
    # Bootstrap observations are per-game aggregates, not repeated alt thresholds.
    means = np.array([np.mean(rng.choice(values, size=len(values), replace=True)) for _ in range(1000)])
    return [float(v) for v in np.quantile(means, [.025, .975])]


def wilson(y):
    n = len(y)
    if not n:
        return [None, None]
    p, z = np.mean(y), 1.96
    center = (p + z*z/(2*n)) / (1 + z*z/n)
    radius = z * np.sqrt(p*(1-p)/n + z*z/(4*n*n)) / (1+z*z/n)
    return [float(center-radius), float(center+radius)]


def cluster_gap_ci(frame):
    grouped = (frame.y-frame.p).groupby(frame.game_id).agg(['sum', 'count'])
    if len(grouped) < 2:
        return [None, None]
    sums, counts = grouped['sum'].to_numpy(), grouped['count'].to_numpy()
    rng = np.random.default_rng(20261103)
    estimates = []
    for _ in range(1000):
        indices = rng.integers(0, len(grouped), len(grouped))
        estimates.append(sums[indices].sum()/counts[indices].sum())
    return [float(v) for v in np.quantile(estimates, [.025,.975])]


def rows_at_lines(f):
    rows = []
    for r in f.itertuples(index=False):
        common = dict(game_id=r.game_id, season=r.season, game_day=r.game_day,
                      early=r.min_games < 5, min_games=r.min_games)
        market_home = paired_fair(r.home_ml, r.away_ml).item()
        contracts = [('moneyline', r.p_home_win, float(r.margin > 0), market_home,
                      r.home_ml, r.away_ml, 0.)]
        if pd.notna(r.home_spread):
            threshold = -r.home_spread
            push = eq_probability(r.mean_margin, r.sd_margin, threshold, True) if threshold == int(threshold) else 0.
            p = gt_probability(r.mean_margin, r.sd_margin, threshold, True) / (1 - push)
            if r.margin != threshold:
                contracts.append(('spread', p, float(r.margin > threshold),
                                  paired_fair(r.home_spread_odds, r.away_spread_odds).item(),
                                  r.home_spread_odds, r.away_spread_odds, threshold))
        if pd.notna(r.total):
            push = eq_probability(r.mean_total, r.sd_total, r.total) if r.total == int(r.total) else 0.
            p = gt_probability(r.mean_total, r.sd_total, r.total) / (1 - push)
            if r.total_points != r.total:
                contracts.append(('total', p, float(r.total_points > r.total),
                                  paired_fair(r.over_odds, r.under_odds).item(),
                                  r.over_odds, r.under_odds, r.total))
        for kind, p, y, market, price_a, price_b, line in contracts:
            side_a = p >= .5
            odds = price_a if side_a else price_b
            rows.append(dict(**common, kind=kind, p=float(p if side_a else 1-p),
                             y=y if side_a else 1-y, market_p=float(market if side_a else 1-market),
                             offered_implied=float(implied(odds)) if pd.notna(odds) else np.nan,
                             american_odds=odds, selected_side='home_or_over' if side_a else 'away_or_under', line=float(line)))
        if pd.notna(r.h1_margin):
            home = r.p_home_h1_win >= r.p_away_h1_win
            rows.append(dict(**common, kind='first_half_winner', p=float(r.p_home_h1_win if home else r.p_away_h1_win),
                             y=float(r.h1_margin > 0 if home else r.h1_margin < 0), market_p=np.nan,
                             offered_implied=np.nan, american_odds=np.nan,
                             selected_side='home' if home else 'away', line=0.))
    return pd.DataFrame(rows)


def alternate_rows(f):
    """Fixed ex-ante grids, NOT historical offered alt lines or traded contracts."""
    rows = []
    for r in f.itertuples(index=False):
        c = dict(game_id=r.game_id, season=r.season, game_day=r.game_day, early=r.min_games < 5)
        for direction in (1, -1):
            for line in (.5, 5.5, 10.5, 15.5, 20.5, 25.5, 30.5, 35.5, 40.5):
                p = gt_probability(direction*r.mean_margin, r.sd_margin, line, True)
                rows.append(dict(**c, kind='synthetic_alt_spread', p=float(p),
                                 y=float(direction*r.margin > line), line=line, direction=direction))
        for line in np.arange(95.5, 206, 10):
            p = gt_probability(r.mean_total, r.sd_total, line)
            over = p >= .5
            rows.append(dict(**c, kind='synthetic_alt_total', p=float(p if over else 1-p),
                             y=float(r.total_points > line) if over else float(r.total_points < line),
                             line=float(line), direction=1 if over else -1))
    return pd.DataFrame(rows)


def reliability(frame):
    rows = []
    bounds = [(0, .5), (.5, .6), (.6, .7), (.7, .75), (.75, .8), (.8, .85), (.85, .9), (.9, .95), (.95, 1.000001)]
    for cohort, base in [('all', frame), ('early_min_games_lt5', frame[frame.early]), ('regular', frame[~frame.early])]:
        for kind, g in base.groupby('kind'):
            for lo, hi in bounds:
                b = g[(g.p >= lo) & (g.p < hi)]
                if not len(b):
                    continue
                ci = cluster_gap_ci(b)
                hit_ci = wilson(b.y) if b.game_id.nunique() == len(b) else [None, None]
                rows.append(dict(cohort=cohort, kind=kind, bucket=f'{lo:.0%}-{min(hi,1):.0%}',
                                 n=len(b), unique_games=b.game_id.nunique(), predicted=float(b.p.mean()),
                                 observed=float(b.y.mean()), gap=float((b.y-b.p).mean()),
                                 gap_ci_low=ci[0], gap_ci_high=ci[1], hit_ci_low=hit_ci[0], hit_ci_high=hit_ci[1]))
    return pd.DataFrame(rows)


def comparisons(frame):
    rows = []
    for season in ['pooled', 2025, 2026]:
        subset = frame if season == 'pooled' else frame[frame.season == season]
        for cohort, base in [('all', subset), ('early_min_games_lt5', subset[subset.early]), ('regular', subset[~subset.early])]:
            for kind, g in base.groupby('kind'):
                stats = dict(season=season, cohort=cohort, kind=kind, model=score_metrics(g.p, g.y))
                paired = g[g.market_p.notna()].copy()
                stats['paired_model'] = score_metrics(paired.p, paired.y)
                stats['market'] = score_metrics(paired.market_p, paired.y)
                if len(paired):
                    delta = (paired.p-paired.y)**2 - (paired.market_p-paired.y)**2
                    stats['brier_model_minus_market'] = float(delta.mean())
                    stats['brier_delta_95ci'] = mean_ci(delta)
                    # Offered sportsbook price, not de-vig probability, determines return.
                    selected = paired[(paired.p-paired.offered_implied >= .03) & paired.offered_implied.between(0, 1)]
                    returns = selected.y / selected.offered_implied - 1
                    stats['price_edge_3pp'] = dict(n=len(selected), roi=float(returns.mean()) if len(selected) else None,
                                                  roi_95ci=mean_ci(returns))
                rows.append(stats)
    return rows


def main():
    features = pd.read_parquet(DATA / 'features.parquet')
    finals = features[features.final & features.margin.notna() & (features.margin != 0)]
    predictions, calibrators = [], {}
    for season in [2025, 2026]:
        train = finals[(finals.season >= 2024) & (finals.season < season)]
        cal = fit_calibrator(train)
        calibrators[str(season)] = cal
        predicted = apply_calibrator(finals[finals.season == season], cal)
        predictions.append(predicted)
        print('OOS', season, len(predicted), flush=True)
    oos = pd.concat(predictions, ignore_index=True)
    closing = pd.read_parquet(DATA / 'closing_lines.parquet')
    oos = oos.merge(closing.drop(columns=['season']), on='game_id', how='left', validate='one_to_one')
    oos.to_parquet(DATA / 'oos_predictions.parquet', index=False)
    rows = rows_at_lines(oos)
    rows.to_parquet(DATA / 'oos_contracts.parquet', index=False)
    alt = alternate_rows(oos)
    alt.to_parquet(DATA / 'oos_synthetic_alts.parquet', index=False)
    rel = reliability(pd.concat([rows, alt], ignore_index=True))
    rel.to_csv(HERE / 'reliability.csv', index=False)
    # Calibration on line-covered games prevents unpriced D1/non-D1 mismatches
    # from making the evaluation look stronger than the actual market universe.
    ml_ids = set(oos.loc[oos.home_ml.notna() & oos.away_ml.notna(), 'game_id'])
    spread_ids = set(oos.loc[oos.home_spread.notna() & oos.home_spread_odds.notna() & oos.away_spread_odds.notna(), 'game_id'])
    total_ids = set(oos.loc[oos.total.notna() & oos.over_odds.notna() & oos.under_odds.notna(), 'game_id'])
    priced_rows = rows[rows.market_p.notna() | ((rows.kind == 'first_half_winner') & rows.game_id.isin(ml_ids))]
    priced_alts = alt[((alt.kind == 'synthetic_alt_spread') & alt.game_id.isin(spread_ids)) |
                     ((alt.kind == 'synthetic_alt_total') & alt.game_id.isin(total_ids))]
    market_rel = reliability(pd.concat([priced_rows, priced_alts], ignore_index=True))
    market_rel.to_csv(HERE / 'reliability_market_covered.csv', index=False)
    metrics = comparisons(rows)
    save_json(HERE / 'metrics.json', dict(created_at=now(), comparisons=metrics, calibrators=calibrators,
              evaluation='prior seasons only; all synthetic alt rows share game clusters'))
    production = fit_calibrator(finals[finals.season.between(2024, 2026)])
    save_json(DATA / 'production_calibration.json', production)
    today = apply_calibrator(features[features.season == 2027], production)
    today.to_parquet(DATA / 'current_predictions.parquet', index=False)
    # Evidence gates intentionally require paired superiority, not just high p.
    gates = {}
    kind_map = dict(moneyline='moneyline', spread='spread', total='total', first_half_winner='first_half_winner')
    for kind in kind_map:
        comp = next(x for x in metrics if x['season'] == 'pooled' and x['cohort'] == 'all' and x['kind'] == kind)
        upper = comp.get('brier_delta_95ci', [None, None])[1]
        supported = upper is not None and upper < 0
        reliability_kind = {'spread': 'synthetic_alt_spread', 'total': 'synthetic_alt_total'}.get(kind, kind)
        cells = market_rel[(market_rel.kind == reliability_kind) & (market_rel.cohort == 'all')]
        buckets = {}
        for cell in cells.itertuples(index=False):
            approved = (cell.unique_games >= 200 and pd.notna(cell.gap_ci_low)
                        and cell.gap_ci_low >= -.04 and cell.gap_ci_high <= .04)
            buckets[cell.bucket] = dict(eligible=bool(approved), n=int(cell.n), unique_games=int(cell.unique_games),
                                       predicted=float(cell.predicted), observed=float(cell.observed),
                                       gap_95ci=[float(cell.gap_ci_low), float(cell.gap_ci_high)])
        gates[kind] = dict(eligible=supported, paired_market_superiority_95ci=supported,
                          probability_buckets=buckets,
                          reason='paired OOS market superiority demonstrated' if supported else 'no demonstrated paired OOS edge over closing market')
    save_json(HERE / 'validation_gates.json', dict(created_at=now(), kinds=gates))
    print(json.dumps(gates, indent=2))


if __name__ == '__main__':
    main()
