"""One-shot, preregistered historical RB role mean-reversion comparison."""
from pathlib import Path
import hashlib
import json
import subprocess

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
LEDGER = ROOT / 'research/codex_manager/look_ledger'
FAMILY = 'nfl|running_back_offensive_snap_share_50|short_vs_long_role_mean_reversion'
SAMPLE = 'NFL-RB-SNAP-SHARE-2024-2025-PRIOR10'
FILES = [ROOT / f'data/raw/nfl_v2/snap_counts_{y}.csv' for y in range(2020, 2026)]
HASHES = ['512e35f17d076eb5d99b933c4a144eb95dcddf40c0320dbb397cae3c35683716', '8e4dae054a4749cf2d4919508d9161a6068fd67509979aefa385bfb3803d0ee5', '0018a4833fbf0f825286c1c27450c6254391b548d6c55bcde728e93e4816815a', '303b61aa5c33ffda863f93a750fc14483f397f9187ad502b1ce71e9b516a64c0', 'a2aa58efe093f8aa0ad5aadf09f81d8ec690a1183bd2dde68d20e7f109a9c335', '3fc2deb0e9ad86d34d4578cb80bb21c95253e088ee22ca028adf46f7485eff1f']
COLS = ['game_id', 'season', 'game_type', 'week', 'pfr_player_id', 'position', 'offense_snaps', 'offense_pct']


def forecast(prior):
    if len(prior) < 10 or not all(y in (0, 1) for y in prior):
        raise ValueError('expected at least ten binary appearances')
    history = prior[-10:]
    p = (1 + sum(history[-3:])) / 5
    long_p = (1 + sum(history)) / 12
    return p, .5 * p + .5 * long_p


def prepare(raw):
    d = raw.loc[raw.position.eq('RB'), COLS].copy()
    counts = {'rb_input_rows': len(d)}
    for c in ('season', 'week', 'offense_snaps', 'offense_pct'):
        d[c] = pd.to_numeric(d[c], errors='coerce')
    valid = (d.game_type.eq('REG') & d.season.between(2020, 2025) & d.week.between(1, 18)
             & d.season.eq(np.floor(d.season)) & d.week.eq(np.floor(d.week))
             & d.offense_snaps.gt(0) & d.offense_snaps.eq(np.floor(d.offense_snaps))
             & d.offense_pct.between(0, 1) & d.pfr_player_id.notna() & d.game_id.notna()
             & d.pfr_player_id.astype(str).str.strip().ne('') & d.game_id.astype(str).str.strip().ne(''))
    counts['invalid_rows'] = int((~valid).sum())
    d = d.loc[valid].copy()
    duplicate = d.duplicated(['pfr_player_id', 'game_id'], keep=False) | d.duplicated(['pfr_player_id', 'season', 'week'], keep=False)
    counts['duplicate_rows'] = int(duplicate.sum())
    d = d.loc[~duplicate].sort_values(['pfr_player_id', 'season', 'week', 'game_id'], kind='stable')
    d['y'] = d.offense_pct.ge(.5).astype(int)
    rows = []
    for _, group in d.groupby('pfr_player_id', sort=False):
        prior = []
        for x in group.itertuples(index=False):
            if len(prior) >= 10 and x.season in (2024, 2025):
                p, q = forecast(prior)
                rows.append((x.game_id, x.pfr_player_id, int(x.season), int(x.week), int(x.y), p, q))
            prior.append(x.y)
    counts['valid_rows'] = len(d)
    return pd.DataFrame(rows, columns=['game', 'player', 'season', 'week', 'y', 'base', 'candidate']), counts


def score(z):
    if z.empty or z.game.nunique() < 2 or z.y.nunique() != 2:
        raise ValueError('insufficient games or outcome classes')
    y, a, b = (z[c].to_numpy(float) for c in ['y', 'base', 'candidate'])
    if not (np.isfinite(a).all() and np.isfinite(b).all() and ((a > 0) & (a < 1) & (b > 0) & (b < 1)).all()):
        raise ValueError('invalid probability')
    ids, games = pd.factorize(z.game, sort=True)
    n = len(games)
    weights = np.random.default_rng(27859).multinomial(n, np.full(n, 1/n), size=5000)
    denominator = weights @ np.bincount(ids, minlength=n)
    out = {}; pvals = []
    for metric in ('brier', 'log_loss'):
        if metric == 'brier':
            sa, sb = (a-y)**2, (b-y)**2
        else:
            aa, bb = np.clip(a, .001, .999), np.clip(b, .001, .999)
            sa = -y*np.log(aa)-(1-y)*np.log1p(-aa)
            sb = -y*np.log(bb)-(1-y)*np.log1p(-bb)
        delta = float((sb-sa).mean())
        boot = (weights @ np.bincount(ids, weights=sb-sa, minlength=n)) / denominator
        pvals.append((1 + np.count_nonzero(np.abs(boot-delta) >= abs(delta))) / 5001)
        out[metric] = {'baseline': float(sa.mean()), 'candidate': float(sb.mean()), 'difference': delta, 'ci95': np.quantile(boot, [.025, .975]).tolist()}
    order = np.argsort(pvals); adjusted = np.zeros(2); previous = 0.
    for rank, i in enumerate(order):
        previous = max(previous, min(1., pvals[i]*(2-rank))); adjusted[i] = previous
    for metric, p in zip(('brier', 'log_loss'), adjusted):
        out[metric]['holm_p'] = float(p)
    band = (b >= .7) & (b <= .9)
    return {'band_70_90': {'n': int(band.sum()), 'mean_p': float(b[band].mean()) if band.any() else None, 'observed': float(y[band].mean()) if band.any() else None}, 'n': len(z), 'games': n, 'players': int(z.player.nunique()), 'seasons': {str(s): int((z.season == s).sum()) for s in (2024, 2025)}, 'observed': float(y.mean()), 'mean_baseline': float(a.mean()), 'mean_candidate': float(b.mean()), 'scores': out}


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(1024*1024), b''):
            h.update(block)
    return h.hexdigest()


def main():
    look = LEDGER / 'NFL_R27859_RB_ROLE_REVERSION_LOOK.jsonl'
    scored = LEDGER / 'NFL_R27859_RB_ROLE_REVERSION_SCORED.jsonl'
    if scored.exists() or (HERE/'results.json').exists():
        raise RuntimeError('already scored; no rerun')
    for path in (HERE/'PREREG.md', look):
        rel = str(path.relative_to(ROOT))
        if subprocess.check_output(['git', 'show', 'HEAD:' + rel], cwd=ROOT) != path.read_bytes():
            raise RuntimeError('registration not committed or modified')
    for path in LEDGER.glob('*.jsonl'):
        for line in path.read_text().splitlines():
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                continue
            if str(record.get('status', '')).upper().startswith('SCORED') and (record.get('family_id') == FAMILY or record.get('sample_id') == SAMPLE):
                raise RuntimeError('conflicting prior score')
    if [digest(p) for p in FILES] != HASHES:
        raise RuntimeError('input hash mismatch')
    data = pd.concat([pd.read_csv(p, usecols=COLS, low_memory=False) for p in FILES], ignore_index=True)
    z, counts = prepare(data)
    result = score(z); result['counts'] = counts; result['input_sha256'] = HASHES
    if [digest(p) for p in FILES] != HASHES:
        raise RuntimeError('input changed while scoring')
    with (HERE/'results.json').open('x') as f:
        json.dump(result, f, indent=2); f.write('\n')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
