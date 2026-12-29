"""Fixed, paper-only historical college playing-time distribution comparison."""
from pathlib import Path
import hashlib
import json
import subprocess

import numpy as np
import pandas as pd
from scipy.stats import norm

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
LOOK = ROOT / 'research/codex_manager/look_ledger/NCAAB_R27798_MINUTES_TREND_LOOK.jsonl'
SCORED = ROOT / 'research/codex_manager/look_ledger/NCAAB_R27798_MINUTES_TREND_SCORED.jsonl'
COLUMNS = ['game_id', 'season', 'game_date', 'athlete_id', 'minutes', 'did_not_play']


def logit_minutes(m):
    m = np.asarray(m, dtype=float)
    return np.log((m + .5) / (60.5 - m))


def prepare(data):
    d = data[COLUMNS].copy()
    d['game_date'] = pd.to_datetime(d.game_date, errors='coerce', utc=True).dt.normalize()
    for k in ['game_id', 'season', 'athlete_id', 'minutes']:
        d[k] = pd.to_numeric(d[k], errors='coerce')
    valid = (d.season.isin([2023, 2024, 2025, 2026]) & d.did_not_play.eq(False)
             & d.game_date.notna() & np.isfinite(d.game_id) & (d.game_id > 0)
             & np.isfinite(d.athlete_id) & (d.athlete_id > 0)
             & np.isfinite(d.minutes) & d.minutes.gt(0) & d.minutes.le(60))
    x = d.loc[valid].copy()
    counts = {'input_rows': len(d), 'invalid_or_other_rows': int((~valid).sum())}
    for keys, name in [(['athlete_id', 'game_id'], 'duplicate_player_game_rows_removed'),
                       (['athlete_id', 'game_date'], 'duplicate_player_date_rows_removed')]:
        n = len(x)
        x = x.loc[~x.duplicated(keys, keep=False)].copy()
        counts[name] = n-len(x)
    x = x.sort_values(['athlete_id', 'game_date', 'game_id'], kind='stable')
    grouped = x.groupby('athlete_id', sort=False)['minutes']
    x['raw_mean'] = grouped.transform(lambda s: s.shift().rolling(10, min_periods=7).mean())
    x['raw_sd'] = grouped.transform(lambda s: s.shift().rolling(10, min_periods=7).std()).clip(lower=4.)
    x['recent'] = grouped.transform(lambda s: s.shift().rolling(3, min_periods=3).mean())
    x['prior_count'] = grouped.transform(lambda s: s.shift().rolling(10, min_periods=7).count())
    x['older'] = (x.raw_mean*x.prior_count - 3*x.recent)/(x.prior_count-3)
    x['trend_mean'] = x.raw_mean + .5*(x.recent-x.older)
    n = len(x)
    x = x.loc[x.season.isin([2025, 2026]) & x.raw_mean.notna() & x.trend_mean.notna()].copy()
    counts['history_or_insufficient_rows'] = n-len(x)
    return x, counts


def probabilities(x, threshold):
    a = norm.sf(threshold, loc=x.raw_mean.to_numpy(), scale=x.raw_sd.to_numpy())
    b = norm.sf(threshold, loc=x.trend_mean.to_numpy(), scale=x.raw_sd.to_numpy())
    return a, b


def holm(ps):
    out = np.empty(len(ps)); previous = 0.
    for rank, i in enumerate(np.argsort(ps)):
        previous = max(previous, min(1., (len(ps)-rank)*ps[i])); out[i] = previous
    return out


def calculate(x, draws=5000):
    if x.empty:
        raise ValueError('no evaluation rows')
    ids, games = pd.factorize(x.game_id, sort=True)
    ng = len(games)
    if ng < 2: raise ValueError('at least two games required')
    counts = np.bincount(ids, minlength=ng)
    metrics, desc, group_sums = [], [], []
    for k in (20, 30):
        y = (x.minutes.to_numpy() >= k).astype(float)
        a, b = probabilities(x, k)
        band = (b >= .70) & (b <= .90)
        desc.append({'threshold':k, 'baseline_mean':float(a.mean()), 'candidate_mean':float(b.mean()),
                     'hit_rate':float(y.mean()), 'hits':int(y.sum()),
                     'band_70_90':{'n':int(band.sum()), 'mean_p':float(b[band].mean()) if band.any() else None,
                                   'hit_rate':float(y[band].mean()) if band.any() else None}})
        for metric in ('brier', 'log_loss'):
            if metric == 'brier':
                la, lb = (a-y)**2, (b-y)**2
            else:
                pa, pb = np.clip(a, .001, .999), np.clip(b, .001, .999)
                la = -(y*np.log(pa)+(1-y)*np.log1p(-pa))
                lb = -(y*np.log(pb)+(1-y)*np.log1p(-pb))
            delta = lb-la
            metrics.append({'threshold':k, 'metric':metric, 'baseline':float(la.mean()),
                            'candidate':float(lb.mean()), 'difference':float(delta.mean())})
            group_sums.append(np.bincount(ids, weights=delta, minlength=ng))
    sums = np.column_stack(group_sums)
    rng = np.random.default_rng(27798)
    boots = []
    for start in range(0, draws, 100):
        weights = rng.multinomial(ng, np.full(ng, 1/ng), size=min(100, draws-start))
        boots.append((weights @ sums)/(weights @ counts)[:, None])
    boot = np.concatenate(boots)
    points = np.array([m['difference'] for m in metrics])
    p = (1+np.sum(np.abs(boot-points) >= np.abs(points), axis=0))/(draws+1)
    for i, (row, adjusted) in enumerate(zip(metrics, holm(p))):
        row['ci95'] = np.quantile(boot[:,i], [.025, .975]).tolist()
        row['holm_p'] = float(adjusted)
    return {'rows':len(x), 'games':ng, 'players':int(x.athlete_id.nunique()),
            'by_season':{str(k):int(v) for k,v in x.groupby('season').size().items()},
            'descriptive':desc, 'metrics':metrics}


def main():
    if SCORED.exists() or (OUT/'results.json').exists():
        raise RuntimeError('look already scored; do not repeat')
    reg = json.loads(LOOK.read_text())
    if reg['status'] != 'PLANNED' or reg['look_index'] != 1: raise RuntimeError('invalid registration')
    commit = subprocess.check_output(['git','log','-1','--format=%H','--',str(OUT/'PREREG.md')], cwd=ROOT, text=True).strip()
    for p in [OUT/'PREREG.md', LOOK]:
        content = subprocess.check_output(['git','show',f'{commit}:{p.relative_to(ROOT)}'], cwd=ROOT)
        if content != p.read_bytes(): raise RuntimeError('registration is not committed unchanged')
    frames, hashes = [], {}
    for year in range(2023, 2027):
        p = ROOT/f'data/cbb/player_box_{year}.parquet'
        hashes[str(p.relative_to(ROOT))] = hashlib.sha256(p.read_bytes()).hexdigest()
        frames.append(pd.read_parquet(p, columns=COLUMNS))
    prior = json.loads((ROOT/'research/codex_buckwild_2026-11-17/round_27797/results.json').read_text())
    if hashes != prior['source_sha256']: raise RuntimeError('source hashes differ from registered sample')
    x, exclusions = prepare(pd.concat(frames, ignore_index=True))
    if len(x) != prior['rows'] or x.game_id.nunique() != prior['games'] or x.athlete_id.nunique() != prior['players'] or exclusions != prior['exclusions']:
        raise RuntimeError('sample mismatch')
    result = {'prereg_commit':commit, 'source_sha256':hashes, 'exclusions':exclusions, **calculate(x)}
    with (OUT/'results.json').open('x') as f: json.dump(result, f, indent=2); f.write('\n')
    print(json.dumps(result, indent=2))


if __name__ == '__main__': main()
