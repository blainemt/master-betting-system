"""One-shot exploratory first-observed receiver snap-share study."""
from pathlib import Path
import hashlib
import json
import subprocess

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
LEDGER = ROOT / 'research/codex_manager/look_ledger'
FAMILY = 'nfl|wide_receiver_offensive_snap_share_50|first_observed_role_uncertainty_shrink'
SAMPLE = 'NFL-WR-FIRST-OBSERVED-SNAP50-2024-2025'
HASHES = ['512e35f17d076eb5d99b933c4a144eb95dcddf40c0320dbb397cae3c35683716', '8e4dae054a4749cf2d4919508d9161a6068fd67509979aefa385bfb3803d0ee5', '0018a4833fbf0f825286c1c27450c6254391b548d6c55bcde728e93e4816815a', '303b61aa5c33ffda863f93a750fc14483f397f9187ad502b1ce71e9b516a64c0', 'a2aa58efe093f8aa0ad5aadf09f81d8ec690a1183bd2dde68d20e7f109a9c335', '3fc2deb0e9ad86d34d4578cb80bb21c95253e088ee22ca028adf46f7485eff1f']
FILES = [ROOT / f'data/raw/nfl_v2/snap_counts_{year}.csv' for year in range(2020, 2026)]
COLUMNS = ['game_id', 'season', 'game_type', 'week', 'pfr_player_id', 'position', 'offense_snaps', 'offense_pct', 'defense_snaps', 'st_snaps']


def forecast(prior):
    if not 2 <= len(prior) <= 5 or not all(y in (0, 1) for y in prior):
        raise ValueError('expected 2–5 binary previous appearances')
    p = (1 + sum(prior)) / (2 + len(prior))
    return p, .75 * p + .125


def prepare(raw):
    d = raw[COLUMNS].copy()
    for c in ('season', 'week', 'offense_snaps', 'offense_pct', 'defense_snaps', 'st_snaps'):
        d[c] = pd.to_numeric(d[c], errors='coerce')
    valid_id = d.pfr_player_id.notna() & d.game_id.notna() & d.pfr_player_id.astype(str).str.strip().ne('') & d.game_id.astype(str).str.strip().ne('')
    basic = (valid_id & d.game_type.eq('REG') & d.season.between(2020, 2025) & d.week.between(1, 18)
             & d.season.eq(np.floor(d.season)) & d.week.eq(np.floor(d.week)))
    observed = basic & (d[['offense_snaps', 'defense_snaps', 'st_snaps']].fillna(0).gt(0).any(axis=1))
    first = d.loc[observed].groupby('pfr_player_id').season.min()
    d['first_season'] = d.pfr_player_id.map(first)
    wr = d.position.eq('WR') & basic & d.offense_snaps.gt(0) & d.offense_snaps.eq(np.floor(d.offense_snaps)) & d.offense_pct.between(0, 1)
    x = d.loc[wr].copy()
    counts = {'input_rows': len(d), 'valid_wr_rows_before_duplicates': len(x)}
    dup = x.duplicated(['pfr_player_id', 'game_id'], keep=False) | x.duplicated(['pfr_player_id', 'season', 'week'], keep=False)
    counts['duplicate_wr_rows_dropped'] = int(dup.sum())
    x = x.loc[~dup & x.season.eq(x.first_season) & x.season.isin([2024, 2025])].sort_values(['pfr_player_id', 'season', 'week', 'game_id'], kind='stable')
    counts['first_observed_wr_appearances'] = len(x)
    rows = []
    for _, g in x.groupby('pfr_player_id', sort=False):
        history = []
        for row in g.itertuples(index=False):
            y = int(row.offense_pct >= .5)
            if 2 <= len(history) <= 5:
                p, q = forecast(history)
                rows.append((row.game_id, row.pfr_player_id, int(row.season), int(row.week), y, p, q))
            history.append(y)
    return pd.DataFrame(rows, columns=['game', 'player', 'season', 'week', 'y', 'base', 'candidate']), counts


def score(z):
    if z.empty or z.game.nunique() < 2 or z.y.nunique() != 2:
        raise ValueError('insufficient games or outcome classes')
    y, a, b = (z[c].to_numpy(float) for c in ['y', 'base', 'candidate'])
    if not (np.isfinite(a).all() and np.isfinite(b).all() and ((a > 0) & (a < 1) & (b > 0) & (b < 1)).all()):
        raise ValueError('invalid probability')
    ids, games = pd.factorize(z.game, sort=True)
    n = len(games)
    weights = np.random.default_rng(27858).multinomial(n, np.full(n, 1/n), size=5000)
    denominator = weights @ np.bincount(ids, minlength=n)
    scores, pvals = {}, []
    for metric in ('brier', 'log_loss'):
        if metric == 'brier':
            sa, sb = (a-y)**2, (b-y)**2
        else:
            sa = -y*np.log(a)-(1-y)*np.log1p(-a)
            sb = -y*np.log(b)-(1-y)*np.log1p(-b)
        delta = float((sb-sa).mean())
        boot = (weights @ np.bincount(ids, weights=sb-sa, minlength=n)) / denominator
        pvals.append((1 + np.count_nonzero(np.abs(boot-delta) >= abs(delta))) / 5001)
        scores[metric] = {'baseline': float(sa.mean()), 'candidate': float(sb.mean()), 'difference': delta, 'ci95': np.quantile(boot, [.025, .975]).tolist()}
    adjusted = np.zeros(2); previous = 0.
    for rank, i in enumerate(np.argsort(pvals)):
        previous = max(previous, min(1., pvals[i] * (2-rank)))
        adjusted[i] = previous
    for metric, p in zip(('brier', 'log_loss'), adjusted):
        scores[metric]['holm_p'] = float(p)
    band = (b >= .7) & (b <= .9)
    return {'n': len(z), 'games': n, 'players': int(z.player.nunique()), 'seasons': {str(s): int((z.season == s).sum()) for s in (2024, 2025)}, 'observed': float(y.mean()), 'mean_baseline': float(a.mean()), 'mean_candidate': float(b.mean()), 'band_70_90': {'n': int(band.sum()), 'mean_p': float(b[band].mean()) if band.any() else None, 'observed': float(y[band].mean()) if band.any() else None}, 'scores': scores}


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(1024*1024), b''):
            h.update(block)
    return h.hexdigest()


def main():
    look = LEDGER / 'NFL_R27858_WR_ROLE_SHRINK_LOOK.jsonl'
    scored = LEDGER / 'NFL_R27858_WR_ROLE_SHRINK_SCORED.jsonl'
    if scored.exists() or (HERE/'results.json').exists():
        raise RuntimeError('already scored; no rerun')
    for path in (HERE/'PREREG.md', look):
        relative = str(path.relative_to(ROOT))
        committed = subprocess.check_output(['git', 'show', 'HEAD:' + relative], cwd=ROOT)
        if path.read_bytes() != committed:
            raise RuntimeError('preregistration is not identical to committed version')
    for ledger in LEDGER.glob('*.jsonl'):
        if ledger == look:
            continue
        with ledger.open() as f:
            for line in f:
                try:
                    row = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if (row.get('family_id') == FAMILY or row.get('sample_id') == SAMPLE) and str(row.get('status', '')).upper().startswith('SCORED'):
                    raise RuntimeError(f'conflicting prior scored entry {ledger}')
    if [digest(f) for f in FILES] != HASHES:
        raise RuntimeError('input hashes changed')
    raw = pd.concat([pd.read_csv(f, usecols=COLUMNS) for f in FILES], ignore_index=True)
    z, counts = prepare(raw)
    result = score(z)
    result['counts'] = counts
    result['input_sha256'] = HASHES
    if [digest(f) for f in FILES] != HASHES:
        raise RuntimeError('input hashes changed during analysis')
    with (HERE/'results.json').open('x') as f:
        json.dump(result, f, indent=2, sort_keys=True)
        f.write('\n')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
