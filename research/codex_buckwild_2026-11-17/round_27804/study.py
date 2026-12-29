"""One registered historical fumble-count comparison; no network or databases."""
from pathlib import Path
import hashlib
import json
import subprocess

import numpy as np
import pandas as pd
from scipy.stats import nbinom, poisson

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
PLAN = ROOT / 'research/codex_manager/look_ledger/NFL_R27804_TEAM_FUMBLES_LOOK.jsonl'
SCORED = ROOT / 'research/codex_manager/look_ledger/NFL_R27804_TEAM_FUMBLES_SCORED.jsonl'
COMMIT = '18314dca1'
COLS = ['player_id', 'game_id', 'team', 'opponent_team', 'season', 'week', 'season_type', 'fumbles_total']


def prepare(data):
    x = data[COLS].copy()
    for c in ['season', 'week', 'fumbles_total']:
        x[c] = pd.to_numeric(x[c], errors='coerce')
    valid = (x.season_type.eq('REG') & x.season.isin(range(2020, 2026)) & x.week.between(1, 18))
    for c in ['player_id', 'game_id', 'team', 'opponent_team']:
        valid &= x[c].notna() & x[c].astype(str).str.strip().ne('')
    for c in ['season', 'week', 'fumbles_total']:
        valid &= np.isfinite(x[c]) & x[c].ge(0) & x[c].eq(np.floor(x[c]))
    excluded = {'invalid_rows': int((~valid).sum())}
    x = x.loc[valid].copy()
    for cols, name in [(['player_id', 'game_id'], 'duplicate_player_game'), (['player_id', 'season', 'week'], 'duplicate_player_week')]:
        duplicate = x.duplicated(cols, keep=False)
        excluded[name] = int(duplicate.sum())
        x = x.loc[~duplicate].copy()
    g = x.groupby(['team', 'game_id'], sort=True, as_index=False).agg(
        season=('season', 'first'), week=('week', 'first'), opponent=('opponent_team', 'first'),
        seasons=('season', 'nunique'), weeks=('week', 'nunique'), opponents=('opponent_team', 'nunique'),
        players=('player_id', 'nunique'), fumbles=('fumbles_total', 'sum'))
    good = (g.seasons.eq(1) & g.weeks.eq(1) & g.opponents.eq(1) & g.players.ge(10))
    excluded['incomplete_or_inconsistent_team_games'] = int((~good).sum())
    g = g.loc[good].copy()
    dup = g.duplicated(['team', 'season', 'week'], keep=False)
    excluded['duplicate_team_weeks'] = int(dup.sum())
    g = g.loc[~dup].sort_values(['team', 'season', 'week'], kind='stable').copy()
    g['mu'] = g.groupby('team', sort=False).fumbles.transform(lambda s: s.shift().rolling(16, min_periods=8).mean())
    target = g.loc[g.season.isin([2024, 2025]) & g.mu.notna()].copy()
    excluded['other_team_games_or_insufficient_history'] = len(g)-len(target)
    return target, excluded


def forecasts(mu, threshold):
    mu = np.asarray(mu, dtype=float)
    if not np.isfinite(mu).all() or (mu < 0).any():
        raise ValueError('invalid mean')
    return poisson.sf(threshold - 1, mu), nbinom.sf(threshold - 1, 2, 2/(2+mu))


def calculate(x):
    codes, games = pd.factorize(x.game_id, sort=True)
    n = len(games)
    if n < 2: raise ValueError('insufficient games')
    counts = np.bincount(codes, minlength=n)
    scores, sums, descriptive = [], [], []
    for threshold in (2, 3):
        y = (x.fumbles.to_numpy() >= threshold).astype(float)
        a, b = forecasts(x.mu.to_numpy(), threshold)
        band = (b >= .70) & (b <= .90)
        descriptive.append({'threshold': threshold, 'baseline_p': float(a.mean()), 'candidate_p': float(b.mean()),
                            'hit_rate': float(y.mean()), 'band_n': int(band.sum()),
                            'band_p': float(b[band].mean()) if band.any() else None,
                            'band_hit_rate': float(y[band].mean()) if band.any() else None})
        for metric in ('brier', 'log_loss'):
            if metric == 'brier': la, lb = (a-y)**2, (b-y)**2
            else:
                aa, bb = np.clip(a, .001, .999), np.clip(b, .001, .999)
                la = -(y*np.log(aa)+(1-y)*np.log1p(-aa))
                lb = -(y*np.log(bb)+(1-y)*np.log1p(-bb))
            delta = lb-la
            scores.append({'threshold': threshold, 'metric': metric, 'baseline': float(la.mean()),
                           'candidate': float(lb.mean()), 'difference': float(delta.mean())})
            sums.append(np.bincount(codes, weights=delta, minlength=n))
    sums = np.column_stack(sums)
    point = np.array([v['difference'] for v in scores])
    rng = np.random.default_rng(27804)
    boot = np.empty((5000, 4))
    for i in range(len(boot)):
        indices = rng.integers(0, n, n)
        boot[i] = sums[indices].sum(axis=0)/counts[indices].sum()
    p = (1+(np.abs(boot-point) >= np.abs(point)).sum(axis=0))/(len(boot)+1)
    adj = np.empty(4); last = 0.
    for rank, j in enumerate(np.argsort(p)):
        last = max(last, min(1., (4-rank)*p[j])); adj[j] = last
    for j, s in enumerate(scores):
        s.update(ci95=np.quantile(boot[:, j], [.025, .975]).tolist(), holm_p=float(adj[j]))
    return {'n_team_games':len(x), 'n_games':n, 'teams':int(x.team.nunique()),
            'by_season':{str(k):int(v) for k,v in x.season.value_counts().sort_index().items()},
            'scores':scores, 'descriptive':descriptive}


def main():
    if SCORED.exists() or (HERE/'results.json').exists(): raise RuntimeError('already scored')
    for path in (HERE/'PREREG.md', PLAN):
        rel = path.relative_to(ROOT).as_posix()
        if subprocess.check_output(['git', 'show', f'{COMMIT}:{rel}'], cwd=ROOT) != path.read_bytes():
            raise RuntimeError('missing or modified committed preregistration')
    plan = json.loads(PLAN.read_text())
    if plan['status'] != 'PLANNED' or plan['conservative_overlapping_team_game_look_index'] != 2:
        raise RuntimeError('invalid plan')
    for p in PLAN.parent.glob('*SCORED*.jsonl'):
        for line in p.read_text().splitlines():
            try: entry = json.loads(line)
            except json.JSONDecodeError: continue
            if entry.get('family_id') == plan['family_id'] or entry.get('sample_id') == plan['sample_id']:
                raise RuntimeError(f'conflicting existing look: {p.name}')
    paths = [ROOT/f'data/raw/nfl_week_{year}.csv' for year in range(2020, 2026)]
    hashes = {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
    data = pd.concat([pd.read_csv(p, usecols=COLS, low_memory=False) for p in paths], ignore_index=True)
    x, exclusions = prepare(data)
    res = calculate(x)
    res.update(exclusions=exclusions, input_sha256=hashes, prereg_commit=COMMIT)
    with (HERE/'results.json').open('x') as f:
        json.dump(res, f, indent=2, allow_nan=False); f.write('\n')
    record = {'record_type':'scored_look', 'status':'SCORED', 'round':27804, 'family_id':plan['family_id'],
              'family_look_index':1, 'sample_id':plan['sample_id'], 'conservative_overlapping_team_game_look_index':2,
              'prereg_commit':COMMIT, 'n_team_games':res['n_team_games'], 'n_games':res['n_games'],
              'holm_p':[s['holm_p'] for s in res['scores']], 'results':'research/codex_buckwild_2026-11-17/round_27804/results.json',
              'report':'research/codex_buckwild_2026-11-17/round_27804/REPORT.md',
              'note':'Exposed historical count proxy; no market pricing or promotion.'}
    with SCORED.open('x') as f: f.write(json.dumps(record, sort_keys=True)+'\n')
    print(json.dumps(res, indent=2))


if __name__ == '__main__': main()
