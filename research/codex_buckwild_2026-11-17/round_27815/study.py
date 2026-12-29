"""One registered, exposed historical game-total/QB-passing joint comparison."""
from pathlib import Path
import hashlib
import json
import subprocess

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
LEDGER = ROOT / 'research/codex_manager/look_ledger'
LOOK = LEDGER / 'NFL_R27815_GAME_QB_UNDERS_LOOK.jsonl'
SCORED = LEDGER / 'NFL_R27815_GAME_QB_UNDERS_SCORED.jsonl'
FAMILY = 'nfl|game_total_qb_passing_under_joint|fixed_fgm'
SAMPLE = 'NFL-GAMETOTAL41-QBPASS224-2024-2025-PRIOR8'
COMMIT = 'a8606e70c'
WEEK_COLS = ['player_id', 'position', 'season', 'week', 'season_type', 'game_id', 'team', 'attempts', 'passing_yards']
GAME_COLS = ['game_id', 'season', 'game_type', 'week', 'home_team', 'away_team', 'home_score', 'away_score']


def custody():
    if SCORED.exists() or (HERE / 'results.json').exists():
        raise RuntimeError('Already scored; refusing to repeat the look')
    for path in (HERE / 'PREREG.md', LOOK):
        saved = subprocess.check_output(['git', 'show', f'{COMMIT}:{path.relative_to(ROOT)}'], cwd=ROOT)
        if saved != path.read_bytes():
            raise RuntimeError('Committed registration mismatch')
    record = json.loads(LOOK.read_text())
    if (record['status'], record['family_id'], record['sample_id']) != ('PLANNED', FAMILY, SAMPLE):
        raise RuntimeError('Invalid registration')
    for ident in (FAMILY, SAMPLE):
        for path in (LEDGER, ROOT / 'research/model_continuous/look_ledger/ledger.json'):
            cmd = ['rg', '-l', '-F', ident, str(path)]
            if path.is_dir():
                cmd += ['-g', '*SCORED.jsonl']
            result = subprocess.run(cmd, text=True, capture_output=True)
            if result.returncode not in (0, 1):
                raise RuntimeError('Ledger search failed')
            if result.stdout.strip():
                raise RuntimeError('Prior scored family/sample look requires audit')


def prepare(weekly, games):
    g = games[GAME_COLS].copy()
    for c in ['season', 'week', 'home_score', 'away_score']:
        g[c] = pd.to_numeric(g[c], errors='coerce')
    valid = g.season.isin(range(2020, 2026)) & g.week.between(1, 18) & g.game_type.eq('REG')
    for c in ['game_id', 'home_team', 'away_team']:
        valid &= g[c].notna() & g[c].astype('string').str.strip().ne('').fillna(False)
    for c in ['home_score', 'away_score']:
        valid &= np.isfinite(g[c]) & g[c].ge(0) & g[c].eq(np.floor(g[c]))
    valid &= g.home_team.ne(g.away_team)
    counts = {'game_input_rows': len(g), 'invalid_or_outside_games': int((~valid).sum())}
    g = g.loc[valid].copy()
    duplicate = g.duplicated('game_id', keep=False)
    counts['duplicate_game_rows'] = int(duplicate.sum())
    g = g.loc[~duplicate].copy().rename(columns={'season': 'game_season', 'week': 'game_week'})
    g['total_hit'] = (g.home_score + g.away_score <= 41).astype(int)

    x = weekly[WEEK_COLS].copy()
    for c in ['season', 'week', 'attempts', 'passing_yards']:
        x[c] = pd.to_numeric(x[c], errors='coerce')
    valid = x.season.isin(range(2020, 2026)) & x.week.between(1, 18) & x.season_type.eq('REG') & x.position.eq('QB')
    for c in ['player_id', 'game_id', 'team']:
        valid &= x[c].notna() & x[c].astype('string').str.strip().ne('').fillna(False)
    for c in ['attempts', 'passing_yards']:
        valid &= np.isfinite(x[c]) & x[c].ge(0) & x[c].eq(np.floor(x[c]))
    counts.update(weekly_input_rows=len(x), invalid_or_outside_weekly=int((~valid).sum()))
    x = x.loc[valid].copy()
    for keys, name in [(['player_id', 'game_id'], 'duplicate_player_game_rows'), (['player_id', 'season', 'week'], 'duplicate_player_week_rows')]:
        duplicate = x.duplicated(keys, keep=False)
        counts[name] = int(duplicate.sum())
        x = x.loc[~duplicate].copy()
    x = x.merge(g, on='game_id', how='inner', validate='many_to_one')
    matched = x.season.eq(x.game_season) & x.week.eq(x.game_week) & (x.team.eq(x.home_team) | x.team.eq(x.away_team))
    counts['inconsistent_join_rows'] = int((~matched).sum())
    x = x.loc[matched].sort_values(['player_id', 'season', 'week', 'game_id'], kind='stable').copy()
    x['pass_hit'] = x.passing_yards.le(224).astype(int)
    group = x.groupby('player_id', sort=False)
    n = group.pass_hit.transform(lambda s: s.shift().rolling(8, min_periods=5).count())
    for event, prob in [('total_hit', 'p'), ('pass_hit', 'q')]:
        x[prob] = (group[event].transform(lambda s: s.shift().rolling(8, min_periods=5).sum()) + 1) / (n + 2)
    x['prior_attempts'] = group.attempts.transform(lambda s: s.shift().rolling(8, min_periods=5).mean())
    x = x.loc[x.season.isin([2024, 2025]) & x.p.notna()].copy()
    counts['qualified_qb_rows'] = len(x)
    x = x.sort_values(['game_id', 'team', 'prior_attempts', 'player_id'], ascending=[True, True, False, True], kind='stable')
    x = x.drop_duplicates(['game_id', 'team'], keep='first')
    counts['selected_team_games'] = len(x)
    return x, counts


def probabilities(p, q):
    p, q = np.asarray(p, dtype=float), np.asarray(q, dtype=float)
    if np.any(~np.isfinite(p)) or np.any(~np.isfinite(q)) or np.any((p < 0) | (p > 1) | (q < 0) | (q > 1)):
        raise ValueError('Invalid marginals')
    return p*q, p*q*(1+.5*(1-p)*(1-q))


def holm(values):
    out = np.zeros(len(values)); last = 0.
    for rank, idx in enumerate(np.argsort(values)):
        last = max(last, min(1., (len(values)-rank)*values[idx])); out[idx] = last
    return out


def calculate(z, draws=5000):
    if z.empty:
        raise ValueError('No eligible team-games')
    codes, games = pd.factorize(z.game_id, sort=True); n = len(games)
    if n < 2:
        raise ValueError('Insufficient games')
    weights = np.random.default_rng(27815).multinomial(n, np.full(n, 1/n), size=draws)
    denom = weights @ np.bincount(codes, minlength=n)
    p, q = z.p.to_numpy(float), z.q.to_numpy(float)
    base_p, candidate_p = probabilities(p, q)
    y = (z.total_hit*z.pass_hit).to_numpy(float)
    scores, pvals = [], []
    for metric in ('brier', 'log_loss'):
        if metric == 'brier':
            base, cand = (base_p-y)**2, (candidate_p-y)**2
        else:
            a, b = np.clip(base_p, .001, .999), np.clip(candidate_p, .001, .999)
            base = -(y*np.log(a)+(1-y)*np.log1p(-a))
            cand = -(y*np.log(b)+(1-y)*np.log1p(-b))
        diff = cand-base; point = float(diff.mean())
        boot = (weights @ np.bincount(codes, weights=diff, minlength=n))/denom
        pvals.append((1+np.count_nonzero(np.abs(boot-point) >= abs(point)))/(draws+1))
        scores.append({'metric': metric, 'baseline': float(base.mean()), 'candidate': float(cand.mean()), 'difference': point, 'game_ci95': np.quantile(boot, [.025, .975]).tolist()})
    for score, value in zip(scores, holm(pvals)):
        score['holm_p'] = float(value)
    band = (candidate_p >= .70) & (candidate_p <= .90)
    return {'n_team_games': len(z), 'n_games': n, 'n_qbs': int(z.player_id.nunique()), 'by_season': {str(k): int(v) for k, v in z.groupby('season').size().items()}, 'total_p': float(p.mean()), 'total_hits': int(z.total_hit.sum()), 'passing_p': float(q.mean()), 'passing_hits': int(z.pass_hit.sum()), 'joint_independence_p': float(base_p.mean()), 'joint_candidate_p': float(candidate_p.mean()), 'joint_hits': int(y.sum()), 'candidate_70_90': {'n': int(band.sum()), 'mean': float(candidate_p[band].mean()) if band.any() else None, 'hit_rate': float(y[band].mean()) if band.any() else None}, 'scores': scores}


def main():
    custody()
    files = [ROOT / f'data/raw/nfl_week_{year}.csv' for year in range(2020, 2026)]
    game_file = ROOT / 'data/raw/nfl_games.csv'
    sources = files + [game_file]
    before = {str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest() for path in sources}
    weekly = pd.concat([pd.read_csv(path, usecols=WEEK_COLS, low_memory=False) for path in files], ignore_index=True)
    games = pd.read_csv(game_file, usecols=GAME_COLS, low_memory=False)
    z, counts = prepare(weekly, games)
    result = calculate(z)
    after = {str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest() for path in sources}
    if after != before:
        raise RuntimeError('Source changed during scoring; result not written')
    result.update(counts=counts, sources_sha256=before, prereg_commit=COMMIT)
    with (HERE / 'results.json').open('x') as f:
        json.dump(result, f, indent=2, allow_nan=False); f.write('\n')
    record = {'record_type': 'scored_look', 'status': 'SCORED', 'round': 27815, 'family_id': FAMILY, 'family_look_index': 1, 'sample_id': SAMPLE, 'sample_look_index': 1, 'max_scored_looks': 3, 'prereg_commit': COMMIT, 'n_team_games': result['n_team_games'], 'n_games': result['n_games'], 'holm_p': [s['holm_p'] for s in result['scores']], 'results_path': str((HERE/'results.json').relative_to(ROOT)), 'report_path': str((HERE/'REPORT.md').relative_to(ROOT)), 'note': 'Exposed historical data; retrospective appearance selection; no prices or promotion.'}
    with SCORED.open('x') as f:
        f.write(json.dumps(record, sort_keys=True)+'\n')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
