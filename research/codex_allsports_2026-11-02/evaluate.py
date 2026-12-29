"""Reproduce independent player backtests without touching operational state."""
import os
os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')
os.environ.setdefault('OMP_NUM_THREADS', '1')
import argparse
import gzip
import json
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import numpy as np
from models.sport_priors.data import ROOT, MARKETS, load
from models.sport_priors.core import build, fit, masses
from models.sport_priors.validation import metrics, paired_loss
OUT = Path(__file__).resolve().parent


def evaluate(sport):
    raw, games = load(sport)
    print(sport, 'loaded', len(raw), 'player games', len(games), 'games', flush=True)
    features, state = build(raw, sport)
    for r in features:
        r['sport'] = sport
    results, artifacts, gate_rows = {}, {}, {}
    # Retain features for precise historical named-player / line replay.
    with gzip.open(OUT / f'{sport}_features.jsonl.gz', 'wt') as f:
        for r in features:
            f.write(json.dumps(r)+'\n')
    with gzip.open(OUT / f'{sport}_oos.jsonl.gz', 'wt') as fp:
        for market, lines in MARKETS[sport].items():
            subset = [r for r in features if r['market'] == market]
            train = [r for r in subset if r['season'] <= 2023]
            cal = [r for r in subset if r['season'] == 2024]
            artifact = fit(train, cal, market)
            if artifact is None:
                results[market] = dict(status='insufficient data', n_train=len(train), n_cal=len(cal))
                continue
            base_train = [dict(r, mean=r['baseline_mean']) for r in train]
            base_cal = [dict(r, mean=r['baseline_mean']) for r in cal]
            base_art = fit(base_train, base_cal, market)
            # Compare the explicitly defined recent-mean baseline without CDF calibration.
            artifacts[market] = dict(artifact, baseline=base_art)
            output = {}
            gate_rows[market] = []
            for season in (2025, 2026):
                test = [r for r in subset if r['season'] == season]
                if not test:
                    continue
                assert artifact['calibration_cutoff'] < min(r['date'] for r in test)
                ps, p_raw, bs, ys, ids, early, detail = [], [], [], [], [], [], []
                for line in lines:
                    mus = np.asarray([r['mean'] for r in test])
                    base_mu = np.asarray([r['baseline_mean'] for r in test])
                    p = masses(mus, line, artifact)[0]
                    pr = masses(mus, line, artifact, calibrated=False)[0]
                    pb = masses(base_mu, line, base_art, calibrated=False)[0]
                    truth = np.asarray([r['y'] > line for r in test], int)
                    for j, r in enumerate(test):
                        row = dict(sport=sport, market=market, season=season, date=r['date'], gid=r['gid'], pid=r['pid'],
                                   name=r['name'], line=line, actual=r['y'], y=int(truth[j]), p=float(p[j]), raw=float(pr[j]),
                                   baseline=float(pb[j]), n_current=r['n_current'], features_asof=r['features_asof'])
                        fp.write(json.dumps(row)+'\n')
                        gate_rows[market].append({k: row[k] for k in ('p', 'y', 'gid', 'line', 'season')})
                    ps.extend(p); p_raw.extend(pr); bs.extend(pb); ys.extend(truth)
                    ids.extend(r['gid'] for r in test); early.extend(r['n_current'] < 7 for r in test)
                    detail.append(dict(line=line, baseline=metrics(pb, truth), raw=metrics(pr, truth), after=metrics(p, truth)))
                ps, bs, ys, p_raw = map(np.asarray, (ps, bs, ys, p_raw))
                early = np.asarray(early)
                output[str(season)] = dict(baseline=metrics(bs, ys, ids), raw=metrics(p_raw, ys, ids), after=metrics(ps, ys, ids),
                    paired=paired_loss(bs, ps, ys, ids), lines=detail,
                    over=metrics(ps, ys, ids), under=metrics(1-ps, 1-ys, ids),
                    early_season=dict(n=int(early.sum()), baseline=metrics(bs[early], ys[early]), after=metrics(ps[early], ys[early])),
                    cold_start=dict(n=sum(r['cold_start'] for r in test)),
                    mean_exposure=float(np.mean([r['projected_exposure'] for r in test])))
            results[market] = dict(status='paper; no priced promotion', calibration=artifact['calibration'], alpha=artifact['alpha'],
                                    n_train=len(train), n_cal=len(cal), tests=output)
            print(sport, market, {s: (v['baseline']['logloss'], v['after']['logloss']) for s,v in output.items()}, flush=True)
    coverage = dict(player_games=len(raw), games=len(games), from_date=min(r['date'] for r in raw), to_date=max(r['date'] for r in raw),
                    seasons={str(s): sum(r['season']==s for r in raw) for s in sorted({r['season'] for r in raw})},
                    exposure_missing=sum(r['exposure_missing'] for r in raw),
                    current_sample_distribution={str(n):sum(r['n_current']==n for r in features if r['season']==2026) for n in range(11)})
    (OUT / f'{sport}_results.json').write_text(json.dumps(dict(coverage=coverage, markets=results), indent=2))
    (OUT / f'{sport}_artifacts.json').write_text(json.dumps(artifacts, indent=2))
    with gzip.open(OUT / f'{sport}_validation.json.gz', 'wt') as f:
        json.dump(gate_rows, f)
    return results


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--sport', choices=['nhl','nfl','cfb','all'], default='all')
    args = parser.parse_args()
    for sport in ('nhl','nfl','cfb') if args.sport == 'all' else (args.sport,):
        evaluate(sport)
