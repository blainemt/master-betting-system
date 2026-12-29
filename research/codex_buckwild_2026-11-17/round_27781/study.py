"""Preregistered paper-only opposing-center rebound joint study."""
from pathlib import Path
import hashlib
import json
import subprocess
import numpy as np
import pandas as pd
from scipy.special import ndtri

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
INPUT = ROOT / 'data/nba_factors/player_features.pkl'
PREREG = 'research/codex_buckwild_2026-11-17/round_27781/PREREG.md'
LOOK = 'research/codex_manager/look_ledger/NBA_R27781_CENTER_JOINT_LOOK.jsonl'


def prepare(data):
    cols = ['gid', 'pid', 'team', 'opp', 'date', 'season', 'posg', 'dnp', 'min', 'reb']
    d = data[cols].copy()
    d['date'] = pd.to_datetime(d.date, errors='coerce', utc=True).dt.normalize()
    for col in ['season', 'dnp', 'min', 'reb']:
        d[col] = pd.to_numeric(d[col], errors='coerce')
    ok = (d.season.isin([2023, 2024, 2025]) & d.posg.eq('C') & d.dnp.eq(0)
          & d[['gid', 'pid', 'team', 'opp', 'date']].notna().all(axis=1)
          & d.team.ne(d.opp) & np.isfinite(d['min']) & (d['min'] > 0)
          & np.isfinite(d.reb) & (d.reb >= 0) & (d.reb % 1 == 0))
    x = d.loc[ok].copy()
    counts = {'input_rows': int(len(d)), 'invalid_or_other_rows': int((~ok).sum())}
    for keys, name in [(['pid', 'gid'], 'duplicate_player_game_rows_removed'),
                       (['pid', 'date'], 'duplicate_player_date_rows_removed')]:
        n = len(x)
        x = x.loc[~x.duplicated(keys, keep=False)].copy()
        counts[name] = n - len(x)
    x = x.sort_values(['pid', 'date', 'gid'], kind='stable')
    grouped = x.groupby('pid', sort=False)
    x['prior_minutes'] = grouped['min'].transform(lambda s: s.shift().rolling(10, min_periods=5).mean())
    x['under'] = (x.reb <= 9).astype(int)
    x['prior_n'] = grouped['under'].transform(lambda s: s.shift().rolling(10, min_periods=5).count())
    x['prior_under'] = grouped['under'].transform(lambda s: s.shift().rolling(10, min_periods=5).sum())
    x['p'] = (1+x.prior_under)/(2+x.prior_n)
    x = x.loc[x.season.isin([2024, 2025]) & x.prior_minutes.notna() & x.p.notna()].copy()
    # All eligible records within a team-game must agree about the game mapping.
    mapping = x[['gid', 'team', 'opp', 'date', 'season']].drop_duplicates()
    bad = mapping.duplicated(['gid', 'team'], keep=False)
    counts['inconsistent_team_mappings'] = int(bad.sum())
    mapping = mapping.loc[~bad]
    mapping = mapping.merge(mapping, left_on=['gid', 'team', 'opp', 'date', 'season'],
                            right_on=['gid', 'opp', 'team', 'date', 'season'],
                            how='inner', suffixes=('', '_other'))
    valid = mapping[['gid', 'team']].drop_duplicates()
    valid = valid.loc[valid.groupby('gid')['team'].transform('size').eq(2)]
    n = len(x)
    x = x.merge(valid, on=['gid', 'team'], validate='many_to_one')
    counts['invalid_mapping_rows_removed'] = n-len(x)
    selected = (x.sort_values(['gid', 'team', 'prior_minutes', 'pid'],
                             ascending=[True, True, False, True], kind='stable')
                  .drop_duplicates(['gid', 'team']))
    pairs = selected.merge(selected, left_on=['gid', 'team', 'opp', 'date', 'season'],
                           right_on=['gid', 'opp', 'team', 'date', 'season'],
                           suffixes=('_a', '_b'), validate='one_to_one')
    pairs = pairs.loc[pairs.team_a < pairs.team_b].copy()
    counts['eligible_games'] = int(len(pairs))
    return pairs, counts


def probabilities(p, q):
    p, q = np.asarray(p, float), np.asarray(q, float)
    if np.any((p <= 0) | (p >= 1) | (q <= 0) | (q >= 1)):
        raise ValueError('invalid probability')
    a, b = ndtri(p), ndtri(q)
    nodes, weights = np.polynomial.legendre.leggauss(32)
    rho = .15
    t = ((nodes+1)*rho/2)[:, None]
    density = np.exp(-(a*a-2*t*a*b+b*b)/(2*(1-t*t)))/(2*np.pi*np.sqrt(1-t*t))
    base = p*q
    return base, base + rho/2*(weights[:, None]*density).sum(axis=0)


def calculate(x, draws=5000):
    p, q = x.p_a.to_numpy(), x.p_b.to_numpy()
    y1, y2 = x.under_a.to_numpy(), x.under_b.to_numpy()
    y = y1*y2
    base, cand = probabilities(p, q)
    n = len(x)
    if n < 2 or x.gid.nunique() != n:
        raise ValueError('insufficient or nonunique games')
    # One selected pair per game, so each row is a complete game cluster.
    rng = np.random.default_rng(27781)
    w = rng.multinomial(n, np.full(n, 1/n), size=draws)
    rows = []
    for metric in ('brier', 'log_loss'):
        if metric == 'brier':
            a, b = (base-y)**2, (cand-y)**2
        else:
            u, v = np.clip(base, .001, .999), np.clip(cand, .001, .999)
            a = -(y*np.log(u)+(1-y)*np.log1p(-u))
            b = -(y*np.log(v)+(1-y)*np.log1p(-v))
        diff = b-a
        point = float(diff.mean())
        boot = (w @ diff)/n
        pval = float((1+np.count_nonzero(np.abs(boot-point) >= abs(point)))/(draws+1))
        rows.append({'metric': metric, 'baseline': float(a.mean()), 'candidate': float(b.mean()),
                     'difference': point, 'game_ci_95': np.quantile(boot, [.025, .975]).tolist(),
                     'raw_p': pval})
    order = np.argsort([r['raw_p'] for r in rows]); prev = 0.
    for rank, i in enumerate(order):
        prev = max(prev, min(1., (len(rows)-rank)*rows[i]['raw_p']))
        rows[i]['holm_p'] = prev
    band = (cand >= .70) & (cand <= .90)
    return {'metrics': rows, 'joint_hit_count': int(y.sum()), 'joint_hit_rate': float(y.mean()),
            'baseline_mean_p': float(base.mean()), 'candidate_mean_p': float(cand.mean()),
            'a_mean_p': float(p.mean()), 'a_hit_rate': float(y1.mean()),
            'b_mean_p': float(q.mean()), 'b_hit_rate': float(y2.mean()),
            'candidate_70_90': {'n': int(band.sum()),
                'mean_p': float(cand[band].mean()) if band.any() else None,
                'hit_rate': float(y[band].mean()) if band.any() else None}}


def main():
    rec = json.loads((ROOT/LOOK).read_text())
    if rec.get('status') != 'PLANNED' or rec.get('round') != 27781:
        raise RuntimeError('registered look required')
    subprocess.run(['git', 'cat-file', '-e', 'HEAD:'+PREREG], cwd=ROOT, check=True)
    subprocess.run(['git', 'diff', '--quiet', 'HEAD', '--', PREREG, LOOK], cwd=ROOT, check=True)
    digest = hashlib.sha256(INPUT.read_bytes()).hexdigest()
    x, counts = prepare(pd.read_pickle(INPUT))
    result = {'registration_commit': 'a4e7ee14c', 'source_sha256': digest, 'counts': counts,
              'games_by_season': {str(k): int(v) for k, v in x.groupby('season').size().items()},
              'min_date': str(x.date.min()), 'max_date': str(x.date.max()), **calculate(x)}
    (OUT/'results.json').write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps(result, indent=2))

if __name__ == '__main__':
    main()
