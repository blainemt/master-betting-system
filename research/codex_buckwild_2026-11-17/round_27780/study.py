"""Registered historical opposing-player under joint; no live data."""
from pathlib import Path
import hashlib
import json
import subprocess
import numpy as np
import pandas as pd
from scipy.special import ndtri
from scipy.stats import poisson

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
PREREG = 'research/codex_buckwild_2026-11-17/round_27780/PREREG.md'
LOOK = 'research/codex_manager/look_ledger/NFL_R27780_OPPOSING_UNDERS_LOOK.jsonl'


def prepare(data):
    d = data.copy()
    numeric = ('season', 'week', 'carries', 'receptions', 'targets')
    for col in numeric:
        d[col] = pd.to_numeric(d[col], errors='coerce')
    ok = (d.season_type.eq('REG') & d.position.isin(['RB', 'WR', 'TE']) &
          d.player_id.notna() & d.game_id.notna() & d.team.notna() & d.opponent_team.notna() &
          d.team.ne(d.opponent_team))
    for col in numeric:
        ok &= np.isfinite(d[col]) & (d[col] >= 0) & (d[col] % 1 == 0)
    x = d.loc[ok, ['player_id', 'game_id', 'team', 'opponent_team', 'position', *numeric]].copy()
    counts = {'input_rows': len(d), 'invalid_or_other_rows': int((~ok).sum())}
    for keys, name in [(['player_id', 'game_id'], 'duplicate_game_rows_removed'),
                       (['player_id', 'season', 'week'], 'duplicate_week_rows_removed')]:
        n = len(x)
        x = x.loc[~x.duplicated(keys, keep=False)].copy()
        counts[name] = n - len(x)
    x = x.sort_values(['player_id', 'season', 'week'], kind='stable')
    for col in ('carries', 'receptions', 'targets'):
        x['prior_' + col] = x.groupby('player_id', sort=False)[col].transform(
            lambda s: s.shift(1).rolling(8, min_periods=5).mean())
    x = x.loc[x.season.isin([2024, 2025]) & x.prior_carries.notna() &
              x.prior_receptions.notna() & x.prior_targets.notna()].copy()
    # Each represented team must have exactly one reciprocal opponent and one season/week.
    maps = x[['game_id', 'team', 'opponent_team', 'season', 'week']].drop_duplicates()
    multi = maps.duplicated(['game_id', 'team'], keep=False)
    bad = maps.loc[multi, ['game_id', 'team']]
    maps = maps.loc[~multi].copy()
    reciprocal = maps.merge(maps, left_on=['game_id', 'team', 'opponent_team', 'season', 'week'],
        right_on=['game_id', 'opponent_team', 'team', 'season', 'week'], suffixes=('', '_other'))
    valid = reciprocal[['game_id', 'team']].drop_duplicates()
    n = len(x)
    x = x.merge(valid, on=['game_id', 'team'], how='inner', validate='many_to_one')
    counts['invalid_mapping_rows_removed'] = n - len(x)
    rb = x.loc[x.position.eq('RB')].sort_values(['game_id', 'team', 'prior_carries', 'player_id'],
         ascending=[True, True, False, True], kind='stable').drop_duplicates(['game_id', 'team'])
    wr = x.loc[x.position.isin(['WR', 'TE'])].sort_values(['game_id', 'team', 'prior_targets', 'player_id'],
         ascending=[True, True, False, True], kind='stable').drop_duplicates(['game_id', 'team'])
    pairs = rb.merge(wr, left_on=['game_id', 'opponent_team', 'team', 'season', 'week'],
        right_on=['game_id', 'team', 'opponent_team', 'season', 'week'],
        suffixes=('_rb', '_wr'), validate='one_to_one')
    counts.update({'pairs': len(pairs), 'games': int(pairs.game_id.nunique())})
    return pairs, counts


def probabilities(rb_mean, wr_mean):
    a, b = np.asarray(rb_mean, float), np.asarray(wr_mean, float)
    if not (np.isfinite(a).all() and np.isfinite(b).all()) or (a < 0).any() or (b < 0).any():
        raise ValueError('invalid means')
    p, q = poisson.cdf(14, a), poisson.cdf(2, b)
    # Endpoints are evaluated by continuity; 1e-12 prevents infinite Gaussian quantiles.
    z1, z2 = ndtri(np.clip(p, 1e-12, 1-1e-12)), ndtri(np.clip(q, 1e-12, 1-1e-12))
    nodes, weights = np.polynomial.legendre.leggauss(32)
    rho = .15
    t = ((nodes + 1) * rho / 2)[:, None]
    density = np.exp(-(z1*z1 - 2*t*z1*z2 + z2*z2)/(2*(1-t*t))) / (2*np.pi*np.sqrt(1-t*t))
    baseline = p*q
    candidate = baseline + rho/2*(weights[:, None]*density).sum(axis=0)
    return p, q, baseline, candidate


def calculate(x, draws=5000):
    p, q, base, candidate = probabilities(x.prior_carries_rb, x.prior_receptions_wr)
    y1 = (x.carries_rb.to_numpy() <= 14).astype(float)
    y2 = (x.receptions_wr.to_numpy() <= 2).astype(float)
    y = y1*y2
    codes, ids = pd.factorize(x.game_id, sort=True)
    n = len(ids)
    w = np.random.default_rng(27780).multinomial(n, np.full(n, 1/n), size=draws)
    denom = w @ np.bincount(codes, minlength=n)
    rows = []
    for metric in ('brier', 'log_loss'):
        if metric == 'brier':
            a, b = (base-y)**2, (candidate-y)**2
        else:
            u, v = np.clip(base, .001, .999), np.clip(candidate, .001, .999)
            a = -(y*np.log(u)+(1-y)*np.log1p(-u))
            b = -(y*np.log(v)+(1-y)*np.log1p(-v))
        diff = b-a
        point = float(diff.mean())
        boot = (w @ np.bincount(codes, weights=diff, minlength=n))/denom
        pv = float((1 + np.count_nonzero(np.abs(boot-point) >= abs(point)))/(draws+1))
        rows.append({'metric': metric, 'baseline': float(a.mean()), 'candidate': float(b.mean()),
                     'difference': point, 'game_ci_95': np.quantile(boot, [.025, .975]).tolist(),
                     'raw_p': pv})
    order = np.argsort([r['raw_p'] for r in rows]); prev = 0.
    for rank, i in enumerate(order):
        prev = max(prev, min(1., (len(rows)-rank)*rows[i]['raw_p']))
        rows[i]['holm_p'] = prev
    band = (candidate >= .70) & (candidate <= .90)
    return {'metrics': rows, 'joint_hit_count': int(y.sum()), 'joint_hit_rate': float(y.mean()),
        'baseline_mean_p': float(base.mean()), 'candidate_mean_p': float(candidate.mean()),
        'rb_mean_p': float(p.mean()), 'rb_hit_rate': float(y1.mean()),
        'wr_mean_p': float(q.mean()), 'wr_hit_rate': float(y2.mean()),
        'candidate_70_90': {'n': int(band.sum()), 'mean_p': float(candidate[band].mean()) if band.any() else None,
                            'hit_rate': float(y[band].mean()) if band.any() else None}}


def main():
    rec = json.loads((ROOT/LOOK).read_text())
    if rec.get('status') != 'PLANNED' or rec.get('round') != 27780:
        raise RuntimeError('registered look required')
    subprocess.run(['git', 'cat-file', '-e', 'HEAD:' + PREREG], cwd=ROOT, check=True)
    subprocess.run(['git', 'diff', '--quiet', 'HEAD', '--', PREREG, LOOK], cwd=ROOT, check=True)
    files = [ROOT/'data/raw'/f'nfl_week_{year}.csv' for year in range(2020, 2026)]
    hashes = {str(f.relative_to(ROOT)): hashlib.sha256(f.read_bytes()).hexdigest() for f in files}
    cols = ['player_id', 'game_id', 'team', 'opponent_team', 'season', 'week', 'season_type',
            'position', 'carries', 'receptions', 'targets']
    data = pd.concat([pd.read_csv(f, usecols=cols, low_memory=False) for f in files], ignore_index=True)
    x, counts = prepare(data)
    if counts['games'] < 2:
        raise RuntimeError('insufficient eligible games')
    result = {'registration_commit': 'f1b58e1be', 'sources_sha256': hashes, 'counts': counts,
              'pairs_by_season': {str(k): int(v) for k, v in x.groupby('season').size().items()},
              **calculate(x)}
    (OUT/'results.json').write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps(result, indent=2))

if __name__ == '__main__':
    main()
