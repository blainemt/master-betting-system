"""One registered, paper-only historical batter strikeout study."""
from pathlib import Path
import hashlib
import json
import subprocess
from collections import defaultdict, deque

import numpy as np
import pandas as pd
from scipy.stats import nbinom

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
LEDGER = ROOT / 'research/codex_manager/look_ledger'
LOOK = LEDGER / 'MLB_R27818_BATTER_K_RECENCY_LOOK.jsonl'
SCORED = LEDGER / 'MLB_R27818_BATTER_K_RECENCY_SCORED.jsonl'
FAMILY = 'mlb|batter_strikeout_count|last10_half_life4_recency_vs_equal_mean'
SAMPLE = 'MLB-BATTER-STRIKEOUTS-2024-2025-PRIOR10'
COMMIT = '10d1a8430'
GAME_COLS = ['game_pk', 'season', 'official_date', 'game_type', 'status']
BAT_COLS = ['game_pk', 'player_id', 'starter', 'plateAppearances', 'strikeOuts']


def custody():
    if SCORED.exists() or (HERE / 'results.json').exists():
        raise RuntimeError('This look has already been scored')
    for path in (HERE / 'PREREG.md', LOOK):
        saved = subprocess.check_output(['git', 'show', f'{COMMIT}:{path.relative_to(ROOT)}'], cwd=ROOT)
        if saved != path.read_bytes():
            raise RuntimeError('Committed registration differs from working file')
    rec = json.loads(LOOK.read_text())
    if rec['status'] != 'PLANNED' or rec['family_id'] != FAMILY or rec['sample_id'] != SAMPLE:
        raise RuntimeError('Invalid planned registration')
    for ident in (FAMILY, SAMPLE):
        matches = subprocess.run(['rg', '-l', '-F', ident, str(LEDGER), '-g', '*SCORED.jsonl'], text=True, capture_output=True)
        if matches.returncode not in (0, 1) or matches.stdout.strip():
            raise RuntimeError(f'Prior scored look or failed ledger search: {ident}')


def prepare(games, batters):
    g = games[GAME_COLS].copy()
    for c in ('game_pk', 'season'):
        g[c] = pd.to_numeric(g[c], errors='coerce')
    g['date'] = pd.to_datetime(g.official_date, errors='coerce', utc=True).dt.normalize()
    valid = (g.season.isin(range(2022, 2026)) & g.game_type.eq('R') &
             g.status.astype('string').str.lower().eq('final').fillna(False) &
             g.date.notna() & g.date.dt.year.eq(g.season) & np.isfinite(g.game_pk) &
             g.game_pk.gt(0) & g.game_pk.eq(np.floor(g.game_pk)))
    counts = {'game_rows': len(g), 'invalid_game_rows': int((~valid).sum())}
    g = g.loc[valid].copy()
    duplicate = g.duplicated('game_pk', keep=False)
    counts['duplicate_game_rows_removed'] = int(duplicate.sum())
    g = g.loc[~duplicate, ['game_pk', 'season', 'date']]
    x = batters[BAT_COLS].copy()
    for col in BAT_COLS:
        x[col] = pd.to_numeric(x[col], errors='coerce')
    valid = x.starter.eq(1)
    for c in ('game_pk', 'player_id', 'plateAppearances', 'strikeOuts'):
        valid &= np.isfinite(x[c]) & x[c].eq(np.floor(x[c]))
    valid &= x.game_pk.gt(0) & x.player_id.gt(0) & x.plateAppearances.gt(0) & x.strikeOuts.ge(0) & x.strikeOuts.le(x.plateAppearances)
    counts['batter_rows'] = len(x)
    counts['nonstarter_or_invalid_rows'] = int((~valid).sum())
    x = x.loc[valid].copy()
    duplicate = x.duplicated(['player_id', 'game_pk'], keep=False)
    counts['duplicate_batter_game_rows_removed'] = int(duplicate.sum())
    x = x.loc[~duplicate].merge(g, on='game_pk', how='inner', validate='many_to_one')
    duplicate = x.duplicated(['player_id', 'date'], keep=False)
    counts['duplicate_batter_date_rows_removed'] = int(duplicate.sum())
    x = x.loc[~duplicate].sort_values(['date', 'game_pk', 'player_id'], kind='stable')
    history = defaultdict(lambda: deque(maxlen=10))
    rows = []
    for group in x.groupby('date', sort=True):
        _, day = group
        for r in day.itertuples(index=False):
            prior = history[r.player_id]
            if r.season in (2024, 2025) and len(prior) >= 5:
                recent = np.array(list(prior)[::-1], dtype=float)
                weights = np.exp2(-np.arange(len(recent))/4)
                rows.append((int(r.game_pk), int(r.player_id), int(r.season), int(r.strikeOuts), float(recent.mean()), float(np.dot(recent, weights)/weights.sum())))
        for r in day.itertuples(index=False):
            history[r.player_id].append(int(r.strikeOuts))
    z = pd.DataFrame(rows, columns=['game', 'player', 'season', 'strikeouts', 'baseline_mu', 'candidate_mu'])
    counts['valid_starts'] = len(x)
    counts['evaluation_starts'] = len(z)
    return z, counts


def holm(pvalues):
    adjusted = np.empty(len(pvalues)); last = 0.
    for rank, i in enumerate(np.argsort(pvalues)):
        last = max(last, min(1., (len(pvalues)-rank)*pvalues[i]))
        adjusted[i] = last
    return adjusted


def calculate(z, draws=5000):
    if z.empty:
        raise ValueError('No eligible observations')
    codes, games = pd.factorize(z.game, sort=True)
    n = len(games)
    if n < 2:
        raise ValueError('Too few games')
    weights = np.random.default_rng(27818).multinomial(n, np.full(n, 1/n), size=draws)
    denominator = weights @ np.bincount(codes, minlength=n)
    scores, description, pvalues = [], [], []
    for threshold in (1, 2):
        y = z.strikeouts.ge(threshold).to_numpy(float)
        mu0 = z.baseline_mu.to_numpy(float); mu1 = z.candidate_mu.to_numpy(float)
        if not np.isfinite(mu0).all() or not np.isfinite(mu1).all() or (mu0 < 0).any() or (mu1 < 0).any():
            raise ValueError('Invalid predictive mean')
        p = nbinom.sf(threshold-1, 1/.15, (1/.15)/(1/.15+mu0))
        q = nbinom.sf(threshold-1, 1/.15, (1/.15)/(1/.15+mu1))
        band = (q >= .70) & (q <= .90)
        description.append({'threshold':threshold, 'baseline_mean':float(p.mean()), 'candidate_mean':float(q.mean()), 'hit_rate':float(y.mean()), 'band_n':int(band.sum()), 'band_mean':float(q[band].mean()) if band.any() else None, 'band_hit':float(y[band].mean()) if band.any() else None})
        for metric in ('brier', 'log_loss'):
            if metric == 'brier':
                a, b = (p-y)**2, (q-y)**2
            else:
                pp, qq = np.clip(p,.001,.999), np.clip(q,.001,.999)
                a = -(y*np.log(pp)+(1-y)*np.log1p(-pp)); b = -(y*np.log(qq)+(1-y)*np.log1p(-qq))
            delta = b-a; point = float(delta.mean())
            boot = (weights @ np.bincount(codes, weights=delta, minlength=n))/denominator
            pvalues.append((1+np.count_nonzero(np.abs(boot-point) >= abs(point)))/(draws+1))
            scores.append({'threshold':threshold, 'metric':metric, 'baseline':float(a.mean()), 'candidate':float(b.mean()), 'difference':point, 'ci95':np.quantile(boot,[.025,.975]).tolist()})
    for row, p in zip(scores, holm(pvalues)):
        row['holm_p'] = float(p)
    return {'n_starts':len(z), 'n_games':n, 'n_batters':int(z.player.nunique()), 'by_season':{str(k):int(v) for k,v in z.groupby('season').size().items()}, 'descriptive':description, 'scores':scores}


def hashes(files):
    return {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in files}


def main():
    custody()
    files = [ROOT/f'research/mlb_specialist/data/{kind}/{year}.parquet' for kind in ('games','box_bat') for year in range(2022, 2026)]
    before = hashes(files)
    games = pd.concat([pd.read_parquet(p, columns=GAME_COLS) for p in files[:4]], ignore_index=True)
    batters = pd.concat([pd.read_parquet(p, columns=BAT_COLS) for p in files[4:]], ignore_index=True)
    z, counts = prepare(games, batters)
    result = calculate(z)
    if hashes(files) != before:
        raise RuntimeError('Source files changed during analysis; results not written')
    result.update(counts=counts, sources_sha256=before, prereg_commit=COMMIT)
    with (HERE/'results.json').open('x') as f:
        json.dump(result, f, indent=2, allow_nan=False); f.write('\n')
    record = {'record_type':'scored_look', 'status':'SCORED', 'round':27818, 'family_id':FAMILY, 'family_look_index':1, 'sample_id':SAMPLE, 'sample_look_index':1, 'max_scored_looks':3, 'prereg_commit':COMMIT, 'n_starts':result['n_starts'], 'n_games':result['n_games'], 'holm_p':[s['holm_p'] for s in result['scores']], 'report_path':'research/codex_buckwild_2026-11-17/round_27818/REPORT.md', 'results_path':'research/codex_buckwild_2026-11-17/round_27818/results.json', 'note':'Exposed historical batter starts, conditional on participation; no prices or promotion.'}
    with SCORED.open('x') as f:
        f.write(json.dumps(record,sort_keys=True)+'\n')
    print(json.dumps(result,indent=2))


if __name__ == '__main__':
    main()
