"""Prior-week empirical correction for an exposed receiver-pair joint; paper only."""
from pathlib import Path
import hashlib
import json
import subprocess

import numpy as np
import pandas as pd
from scipy.stats import poisson

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
LOOK = ROOT / 'research/codex_manager/look_ledger/NFL_R27888_RECEIVER_JOINT_LOOK.jsonl'
SCORED = ROOT / 'research/codex_manager/look_ledger/NFL_R27888_RECEIVER_JOINT_SCORED.jsonl'


def check_hashes():
    for line in (OUT / 'inputs.sha256').read_text().splitlines():
        expected, path = line.split(None, 1)
        if hashlib.sha256((ROOT / path.strip()).read_bytes()).hexdigest() != expected:
            raise ValueError('changed input: ' + path)


def prepare(d):
    # Same logic as R27775, except we keep pre-2024 pairs for residual fitting.
    d = d.copy()
    for name in ('receptions', 'targets', 'season', 'week'):
        d[name] = pd.to_numeric(d[name], errors='coerce')
    ok = (d.season_type.eq('REG') & d.position.isin(['WR', 'TE']) & d.player_id.notna()
          & d.game_id.notna() & d.team.notna())
    for name in ('receptions', 'targets', 'season', 'week'):
        ok &= np.isfinite(d[name]) & (d[name] >= 0) & (d[name] % 1 == 0)
    x = d.loc[ok, ['player_id', 'game_id', 'team', 'season', 'week', 'receptions', 'targets']].copy()
    for keys in (['player_id', 'game_id'], ['player_id', 'season', 'week']):
        x = x.loc[~x.duplicated(keys, keep=False)].copy()
    x = x.sort_values(['player_id', 'season', 'week'], kind='stable')
    for col in ('receptions', 'targets'):
        x['prior_' + col] = x.groupby('player_id', sort=False)[col].transform(
            lambda s: s.shift(1).rolling(8, min_periods=5).mean())
    x = x.loc[x.prior_receptions.notna() & x.prior_targets.notna()].copy()
    g = x.groupby(['game_id', 'team'])
    bad = g.season.transform('nunique').ne(1) | g.week.transform('nunique').ne(1)
    x = x.loc[~bad].sort_values(['game_id', 'team', 'prior_targets', 'player_id'],
                                ascending=[True, True, False, True], kind='stable')
    x['rank'] = x.groupby(['game_id', 'team']).cumcount()
    x = x.loc[x['rank'] < 2]
    a = x.loc[x['rank'] == 0].set_index(['game_id', 'team'])
    b = x.loc[x['rank'] == 1].set_index(['game_id', 'team'])
    cols = ['player_id', 'prior_receptions', 'prior_targets', 'receptions']
    return a[['season', 'week'] + cols].join(b[cols], how='inner', lsuffix='_1', rsuffix='_2').reset_index()


def forecasts(pairs):
    x = pairs.sort_values(['season', 'week', 'game_id', 'team'], kind='stable').copy()
    x['p'] = np.clip(poisson.cdf(2, x.prior_receptions_1), 1e-9, 1-1e-9)
    x['q'] = np.clip(poisson.cdf(2, x.prior_receptions_2), 1e-9, 1-1e-9)
    x['base'] = x.p * x.q
    x['y1'] = (x.receptions_1 <= 2).astype(int)
    x['y2'] = (x.receptions_2 <= 2).astype(int)
    x['y'] = x.y1 * x.y2
    x['residual'] = x.y - x.base
    weeks = x.groupby(['season', 'week'], sort=True).agg(n=('y', 'size'), r=('residual', 'sum'))
    weeks['prior_n'] = weeks.n.cumsum() - weeks.n
    weeks['prior_r'] = weeks.r.cumsum() - weeks.r
    x = x.merge(weeks[['prior_n', 'prior_r']], left_on=['season', 'week'], right_index=True, validate='many_to_one')
    x['candidate'] = np.clip(x.base + x.prior_r / (x.prior_n + 200),
                             np.maximum(0, x.p + x.q - 1), np.minimum(x.p, x.q))
    return x


def score(x, draws=5000):
    y = x.y.to_numpy()
    ids, games = pd.factorize(x.game_id, sort=True)
    n = len(games)
    if n < 2 or len(np.unique(y)) != 2:
        raise ValueError('insufficient outcome variation or games')
    w = np.random.default_rng(27888).multinomial(n, np.full(n, 1/n), size=draws)
    denom = w @ np.bincount(ids, minlength=n)
    rows = []
    for metric in ('brier', 'log_loss'):
        a, b = x.base.to_numpy(), x.candidate.to_numpy()
        if metric == 'brier':
            la, lb = (a-y)**2, (b-y)**2
        else:
            a, b = np.clip(a, .001, .999), np.clip(b, .001, .999)
            la = -(y*np.log(a)+(1-y)*np.log1p(-a))
            lb = -(y*np.log(b)+(1-y)*np.log1p(-b))
        delta = lb-la
        point = float(delta.mean())
        boot = (w @ np.bincount(ids, weights=delta, minlength=n)) / denom
        pv = float((1 + np.count_nonzero(np.abs(boot-point) >= abs(point))) / (draws+1))
        rows.append({'metric': metric, 'baseline': float(la.mean()), 'candidate': float(lb.mean()),
                     'difference': point, 'game_ci_95': np.quantile(boot, [.025, .975]).tolist(), 'raw_p': pv})
    previous = 0.0
    for rank, i in enumerate(np.argsort([r['raw_p'] for r in rows])):
        previous = max(previous, min(1., (len(rows)-rank)*rows[i]['raw_p']))
        rows[i]['holm_p'] = previous
    band = x.candidate.between(.7, .9, inclusive='both')
    return {'metrics': rows, 'pairs': len(x), 'games': n, 'seasons': x.groupby('season').size().to_dict(),
            'observed_joint': float(x.y.mean()), 'joint_hits': int(x.y.sum()),
            'baseline_mean': float(x.base.mean()), 'candidate_mean': float(x.candidate.mean()),
            'first_marginal_mean': float(x.p.mean()), 'first_marginal_hit': float(x.y1.mean()),
            'second_marginal_mean': float(x.q.mean()), 'second_marginal_hit': float(x.y2.mean()),
            'band_n': int(band.sum()), 'band_mean': float(x.loc[band, 'candidate'].mean()) if band.any() else None,
            'band_hit': float(x.loc[band, 'y'].mean()) if band.any() else None,
            'first_test_prior_n': int(x.prior_n.min())}


def main():
    if (OUT / 'results.json').exists() or SCORED.exists():
        raise RuntimeError('one-shot study already scored')
    look = json.loads(LOOK.read_text())
    if look.get('status') != 'PLANNED' or look.get('round') != 27888:
        raise ValueError('planned look missing')
    prereg = 'research/codex_buckwild_2026-11-17/round_27888/PREREG.md'
    for path in (prereg, str(LOOK.relative_to(ROOT)), str((OUT/'inputs.sha256').relative_to(ROOT)),
                 str((OUT/'study.py').relative_to(ROOT)), str((OUT/'test_study.py').relative_to(ROOT))):
        subprocess.run(['git', 'cat-file', '-e', 'HEAD:' + path], cwd=ROOT, check=True)
        subprocess.run(['git', 'diff', '--quiet', 'HEAD', '--', path], cwd=ROOT, check=True)
    check_hashes()
    cols = ['player_id', 'game_id', 'team', 'season', 'week', 'season_type', 'position', 'receptions', 'targets']
    d = pd.concat([pd.read_csv(ROOT / 'data/raw' / f'nfl_week_{yr}.csv', usecols=cols, low_memory=False)
                   for yr in range(2020, 2026)], ignore_index=True)
    x = forecasts(prepare(d))
    x = x.loc[x.season.isin([2024, 2025])].copy()
    if len(x) != 1088 or x.game_id.nunique() != 544 or x.groupby('season').size().to_dict() != {2024: 544, 2025: 544}:
        raise ValueError('R27775 sample coverage mismatch')
    if (x.prior_n < 200).any():
        raise ValueError('insufficient prior pairs')
    result = score(x)
    check_hashes()
    result['prereg_commit'] = '9a94e5d11'
    with (OUT / 'results.json').open('x') as f:
        json.dump(result, f, indent=2, allow_nan=False)
        f.write('\n')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
