"""Preregistered QB passing-yard study; execution requires shared-ledger registration."""
from pathlib import Path
import hashlib
import json
import sys
import numpy as np
import pandas as pd
from scipy.stats import gamma, norm

ROOT = Path(__file__).resolve().parents[5]
OUT = Path(__file__).resolve().parent
FAMILY = 'nfl|qb_passing_yards|gamma_vs_normal_fixed_cv'
SAMPLE = 'nfl_qb_appearances_2024_2025_historical'


def prepare(d):
    a = pd.to_numeric(d.attempts, errors='coerce')
    y = pd.to_numeric(d.passing_yards, errors='coerce')
    s = pd.to_numeric(d.season, errors='coerce')
    w = pd.to_numeric(d.week, errors='coerce')
    valid = (d.season_type.eq('REG') & d.position.eq('QB') & d.player_id.notna() & d.game_id.notna()
             & d.player_id.astype(str).str.strip().ne('') & d.game_id.astype(str).str.strip().ne('')
             & np.isfinite(a) & (a >= 0) & (a == np.floor(a)) & np.isfinite(y)
             & np.isfinite(s) & (s == np.floor(s)) & np.isfinite(w) & (w == np.floor(w)))
    x = d.loc[valid, ['player_id', 'game_id']].copy()
    x['season'], x['week'], x['attempts'], x['yards'] = s[valid].astype(int), w[valid].astype(int), a[valid], y[valid]
    before = len(x)
    x = x.loc[~x.duplicated(['player_id', 'game_id'], keep=False)].copy()
    dup_game = before - len(x)
    before = len(x)
    x = x.loc[~x.duplicated(['player_id', 'season', 'week'], keep=False)].copy()
    dup_week = before - len(x)
    x = x.sort_values(['player_id', 'season', 'week'], kind='stable')
    for col in ('attempts', 'yards'):
        x['prior_' + col] = x.groupby('player_id', sort=False)[col].transform(
            lambda z: z.shift(1).rolling(8, min_periods=5).mean())
    x = x.loc[x.season.isin([2024, 2025]) & (x.prior_attempts >= 15) & (x.prior_yards >= 50)].copy()
    return x, {'input_rows': len(d), 'invalid_or_other': int((~valid).sum()),
               'duplicate_game_rows_removed': dup_game, 'duplicate_player_week_rows_removed': dup_week,
               'eligible_player_games': len(x), 'games': int(x.game_id.nunique())}


def probabilities(mu, threshold):
    return norm.sf(threshold - .5, loc=mu, scale=.35*mu), gamma.sf(threshold - .5, a=1/.35**2, scale=mu*.35**2)


def holm(p):
    p = np.asarray(p); order = np.argsort(p); out = np.empty(len(p)); prev = 0.
    for rank, index in enumerate(order):
        prev = max(prev, min(1., (len(p)-rank)*p[index])); out[index] = prev
    return out


def calculate(x, draws=5000):
    idx, games = pd.factorize(x.game_id, sort=True)
    n = len(games)
    weights = np.random.default_rng(76076).multinomial(n, np.full(n, 1/n), size=draws)
    denominator = weights @ np.bincount(idx, minlength=n)
    results, tests, calibration = [], [], []
    for threshold in (150, 250):
        observed = (x.yards.to_numpy() >= threshold).astype(float)
        baseline, candidate = probabilities(x.prior_yards.to_numpy(), threshold)
        for metric in ('brier', 'log_loss'):
            if metric == 'brier':
                lb, lc = (baseline-observed)**2, (candidate-observed)**2
            else:
                pb, pc = np.clip(baseline, .001, .999), np.clip(candidate, .001, .999)
                lb = -(observed*np.log(pb)+(1-observed)*np.log1p(-pb))
                lc = -(observed*np.log(pc)+(1-observed)*np.log1p(-pc))
            diff = lc-lb; avg = float(diff.mean())
            boot = weights @ np.bincount(idx, weights=diff, minlength=n) / denominator
            tests.append((np.count_nonzero(np.abs(boot-avg) >= abs(avg))+1)/(draws+1))
            results.append({'threshold': threshold, 'metric': metric, 'baseline': float(lb.mean()),
                            'candidate': float(lc.mean()), 'difference': avg,
                            'game_ci_95': np.quantile(boot, [.025, .975]).tolist()})
        mask = (candidate >= .70) & (candidate <= .90)
        calibration.append({'threshold': threshold, 'n': int(mask.sum()),
                            'mean_p': float(candidate[mask].mean()) if mask.any() else None,
                            'hit_rate': float(observed[mask].mean()) if mask.any() else None})
    for row, p in zip(results, holm(tests)): row['holm_p'] = float(p)
    return {'metrics': results, 'calibration': calibration}


def main():
    # Registration is checked before any historical data is opened. The file must be
    # in the shared ledger, outside this round's permitted write scope.
    ledger = ROOT/'research/codex_manager/look_ledger/NFL_QB_PASS_YARDS_R76_LOOK.jsonl'
    if not ledger.is_file():
        sys.exit('Blocked: required shared-ledger registration is absent; no historical data opened.')
    entries = [json.loads(line) for line in ledger.read_text().splitlines() if line.strip()]
    if not any(x.get('status') == 'PLANNED' and x.get('family_id') == FAMILY and
               x.get('sample_id') == SAMPLE for x in entries):
        sys.exit('Blocked: shared registration does not match family and sample.')
    paths = [ROOT/'data/raw'/f'nfl_week_{year}.csv' for year in range(2020, 2026)]
    cols = ['player_id', 'game_id', 'season', 'week', 'season_type', 'position', 'attempts', 'passing_yards']
    hashes = {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
    data = pd.concat([pd.read_csv(p, usecols=cols, low_memory=False) for p in paths], ignore_index=True)
    x, counts = prepare(data)
    if x.empty: sys.exit('No eligible player-games; no scores produced.')
    result = {'sources_sha256': hashes, 'counts': counts,
              'by_test_season': {str(k): int(v) for k, v in x.groupby('season').size().items()}, **calculate(x)}
    (OUT/'results.json').write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps(result, indent=2))


if __name__ == '__main__': main()
