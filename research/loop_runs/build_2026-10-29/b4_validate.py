"""Read-only alternate-strike temporal diagnostic; no network or production writes.

Latest safe pregame snapshot per book, same join/modal selection as odds_hist.eval.
One row per distinct alternate strike, never quote-weighted. Fit NHL points size
on seasons <=2024, evaluate strictly 2025 season (2025-08-01..2026-07-31).
"""
import json
import pickle
import sqlite3
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
from scipy.stats import nbinom, poisson

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
import odds_hist.eval as ev
from engine.line_shift import SIZES

OUT = Path(__file__).parent


def season(date):
    return int(date[:4]) - (int(date[5:7]) < 8)


def shifted(lines, probs, targets, size):
    lines, probs, targets = map(lambda v: np.asarray(v, float), (lines, probs, targets))
    def masses(line, mu):
        d = poisson(mu) if size is None else nbinom(size, size / (size + mu))
        over = d.sf(np.floor(line))
        under = d.cdf(np.ceil(line) - 1)
        return over / (over + under)
    lo, hi = np.full(len(lines), 1e-8), np.maximum(120., lines * 4 + 40)
    for _ in range(50):
        mid = (lo + hi) / 2
        m = masses(lines, mid) < probs
        lo, hi = np.where(m, mid, lo), np.where(m, hi, mid)
    return masses(targets, (lo + hi) / 2)


def bootstrap(diff, games):
    _, inv = np.unique(games, return_inverse=True)
    sums, counts = np.bincount(inv, weights=diff), np.bincount(inv)
    rng = np.random.default_rng(20261029)
    # Batch replicates to keep memory bounded.
    draws = []
    for _ in range(20):
        ix = rng.integers(0, len(sums), (100, len(sums)))
        draws.extend(sums[ix].sum(1) / counts[ix].sum(1))
    return np.quantile(draws, [.025, .975]).tolist()


def metrics(rows, size):
    L = [r['source_line'] for r in rows]; P = np.array([r['source_p'] for r in rows])
    T = [r['line'] for r in rows]; y = np.array([r['y'] for r in rows])
    games = [r['sport'] + ':' + r['gid'] for r in rows]
    pred = dict(naive=P, poisson=shifted(L, P, T, None), nb=shifted(L, P, T, size))
    def ll(p):
        p = np.clip(p, 1e-9, 1-1e-9)
        return -(y*np.log(p)+(1-y)*np.log1p(-p))
    out = dict(n=len(rows), games=len(set(games)), contracts=len({(r['sport'],r['gid'],r['pid'],r['market']) for r in rows}), size=size)
    for name, p in pred.items():
        out[name] = dict(brier=float(np.mean((p-y)**2)), logloss=float(ll(p).mean()))
    for base in ('naive', 'poisson'):
        d = (pred[base]-y)**2 - (pred['nb']-y)**2
        dl = ll(pred[base])-ll(pred['nb'])
        out['nb_vs_' + base] = dict(brier_gain=float(d.mean()), brier_ci=bootstrap(d, games),
                                  logloss_gain=float(dl.mean()), logloss_ci=bootstrap(dl, games))
    return out


def main():
    cache = pickle.load((ROOT/'research/loop_runs/ideas_2026-10-29/cache_contracts.pkl').open('rb'))
    # Reuse cached played outcomes, including the corrected NHL names/regular-game filter.
    originals = {ev.SPORTS[s]: ev.outcomes(ROOT/'data',ev.SPORTS[s]) for s in ['basketball_nba']}
    originals['nhl'] = cache['nhl_box']
    ev.outcomes = lambda root, lg: originals[lg]
    db = sqlite3.connect(f'file:{ROOT}/data/odds_hist.db?mode=ro', uri=True)
    groups = defaultdict(list); coverage = {}; exclusions = defaultdict(int)
    for sport in ('basketball_nba', 'icehockey_nhl'):
        markets = sorted({r['market'] for r in cache[sport]})
        matched, modal, cov = ev.contracts(db, ROOT/'data', sport, markets, include_quotes=True)
        coverage[sport] = {k:v for k,v in cov.items() if k not in ('push_contracts','push_modal_references')}
        sources = {(r['event_id'],r['pid'],r['market']):r for r in modal}
        # Push modal anchors were selected before seeing outcomes. Restore them.
        sources.update({(r['event_id'],r['pid'],r['market']):r for r in cov['push_modal_references']})
        for r in matched:
            src = sources.get((r['event_id'],r['pid'],r['market']))
            if src is None or src['line'] == r['line']: continue
            if src['line'] <= 0 or not .03 < src['market_p'] < .97:
                exclusions['invalid_anchor'] += 1; continue
            groups[(sport,r['market'])].append(dict(r, sport=sport, source_line=src['line'], source_p=src['market_p']))
        exclusions[sport+'_target_pushes'] = sum((r['event_id'],r['pid'],r['market']) in sources and sources[(r['event_id'],r['pid'],r['market'])]['line']!=r['line'] for r in cov['push_contracts'])
    results = {}
    for (sport,market), rows in groups.items():
        train = [r for r in rows if season(r['date']) <= 2024]
        test = [r for r in rows if season(r['date']) == 2025]
        if not train or not test: continue
        size = SIZES[market.removeprefix('player_')]
        fits = None
        if sport == 'icehockey_nhl' and market == 'player_points':
            grid = [2.,5.,8.,12.,20.,35.,60.,100.,None]
            L=[r['source_line'] for r in train]; P=[r['source_p'] for r in train]; T=[r['line'] for r in train]; y=np.array([r['y'] for r in train])
            fits={str(r):float(np.mean((shifted(L,P,T,r)-y)**2)) for r in grid}
            size=min(grid,key=lambda r:fits[str(r)])
        results[sport+'|'+market] = dict(train_n=len(train), train_games=len({r['gid'] for r in train}), nhl_size_train_brier=fits,
                                       holdout=metrics(test,size))
    result = dict(train='season <=2024', holdout='season 2025 only', bootstrap='2000 game-cluster resamples; positive gain favors NB',
                  live_promoted=False, promotion_reason='No historical live model/cal_blend predictions at these alternate strikes; naive book probability is not the live incumbent.',
                  exclusions=dict(exclusions), coverage=coverage, markets=results)
    (OUT/'B4_results.json').write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps({k:v['holdout'] for k,v in results.items()}, indent=2))


if __name__ == '__main__': main()
