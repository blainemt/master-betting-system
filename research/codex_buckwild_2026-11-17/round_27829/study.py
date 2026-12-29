"""One registered paper-only NHL shot-count comparison; never rerun a scored look."""
from pathlib import Path
import gzip
import hashlib
import importlib.util
import json
import subprocess
import numpy as np
import pandas as pd
from scipy.stats import nbinom, poisson

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
LEDGER = ROOT / 'research/codex_manager/look_ledger'
LOOK = LEDGER / 'NHL_R27829_SHOTS_LOOK.jsonl'
SCORED = LEDGER / 'NHL_R27829_SHOTS_SCORED.jsonl'
FAMILY = 'nhl|skater_shots_count|fixed_nb5_vs_poisson_prior20'
SAMPLE = 'NHL-TOP50-202223-NONRINK-SHOTS-2023-2025'
COMMIT = '018d5b745'
SOURCES = [ROOT / 'research/codex_buckwild_2026-11-17/round_27827/source_audit.json.gz'] + [ROOT / f'research/codex_buckwild_2026-11-17/lanes/offfeed_edges/round_{n}/{name}' for n, name in [(69,'players.csv.gz'), (73,'players.csv.gz'), (74,'extra_players.csv.gz')]]
PRIOR_PATH = ROOT / 'research/codex_buckwild_2026-11-17/round_27827/study.py'
spec = importlib.util.spec_from_file_location('r27827', PRIOR_PATH)
prior = importlib.util.module_from_spec(spec)
spec.loader.exec_module(prior)


def hashes():
    return {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in SOURCES}


def custody():
    if SCORED.exists() or (HERE / 'results.json').exists():
        raise RuntimeError('Already scored; do not repeat')
    for p in [HERE / 'PREREG.md', LOOK]:
        if subprocess.check_output(['git', 'show', f'{COMMIT}:{p.relative_to(ROOT)}'], cwd=ROOT) != p.read_bytes():
            raise RuntimeError('Protocol or look differs from registered commit')
    if subprocess.check_output(['git', 'show', f'27ced1449:{PRIOR_PATH.relative_to(ROOT)}'], cwd=ROOT) != PRIOR_PATH.read_bytes():
        raise RuntimeError('Prior validator differs from committed version')
    for path, digest in hashes().items():
        if f'{digest}  {path}' not in (HERE / 'PREREG.md').read_text():
            raise RuntimeError('Source hash mismatch')
    rec = json.loads(LOOK.read_text())
    if (rec['status'], rec['family_id'], rec['sample_id']) != ('PLANNED', FAMILY, SAMPLE):
        raise RuntimeError('Registration mismatch')
    for filename, family in [('NHL_R27827_SCORER_GOALS_SCORED.jsonl', 'nhl|skater_any_goal|prior_shots_shrunk_goal_rate_vs_prior_goals'), ('NHL_R27828_ASSISTS_SCORED.jsonl', 'nhl|skater_assists_count|fixed_nb2_vs_poisson_prior20')]:
        obj = json.loads((LEDGER / filename).read_text())
        if obj.get('status') != 'SCORED' or obj.get('family_id') != family or obj.get('games', obj.get('n_games')) != 1954:
            raise RuntimeError('Overlapping prior look changed')
    for path in LEDGER.glob('*.jsonl'):
        for line in path.read_text().splitlines():
            try:
                obj = json.loads(line)
            except (ValueError, TypeError):
                continue
            if obj.get('status') == 'SCORED' and (obj.get('family_id') == FAMILY or obj.get('sample_id') == SAMPLE):
                raise RuntimeError('Already scored family or sample: ' + str(path))
    data = json.loads((ROOT / 'research/model_continuous/look_ledger/ledger.json').read_text())
    for group in data.values():
        if not isinstance(group, list):
            continue
        for obj in group:
            if isinstance(obj, dict) and (obj.get('family_id') == FAMILY or obj.get('sample_id') == SAMPLE) and (obj.get('looks', 0) > 0 or obj.get('status') == 'CLOSED'):
                raise RuntimeError('Family or sample in continuous ledger')


def prepare(frame, excluded):
    x = frame.sort_values(['player', 'date', 'game'], kind='stable').copy()
    if x.duplicated(['player', 'date']).any():
        raise ValueError('Ambiguous same-day history')
    by = x.groupby('player', sort=False).shots
    x['n'] = by.transform(lambda s: s.shift().rolling(20, min_periods=10).count())
    x['shots_before'] = by.transform(lambda s: s.shift().rolling(20, min_periods=10).sum())
    x = x.loc[x.season.isin([20232024, 20242025]) & x.n.ge(10) & ~x.game.isin(excluded)].copy()
    x['mu'] = (x.shots_before + 3) / (x.n + 1)
    return x


def calculate(z, draws=5000, seed=27829):
    if z.empty or z.game.nunique() < 2 or not np.isfinite(z.mu).all() or (z.mu <= 0).any():
        raise ValueError('Invalid sample')
    m = z.mu.to_numpy(float)
    shots = z.shots.to_numpy(int)
    code, games = pd.factorize(z.game, sort=True)
    ng = len(games)
    rng = np.random.default_rng(seed)
    weights = rng.multinomial(ng, np.full(ng, 1/ng), size=draws)
    denom = weights @ np.bincount(code, minlength=ng)
    scores, summaries = [], []
    for threshold in (2, 4):
        p = poisson.sf(threshold - 1, m)
        q = nbinom.sf(threshold - 1, 5, 5/(5+m))
        y = (shots >= threshold).astype(float)
        band = (q >= .7) & (q <= .9)
        summaries.append({'threshold':threshold, 'observed':float(y.mean()), 'baseline_mean':float(p.mean()), 'candidate_mean':float(q.mean()), 'band_n':int(band.sum()), 'band_mean':float(q[band].mean()) if band.any() else None, 'band_hit':float(y[band].mean()) if band.any() else None})
        for metric in ('brier', 'log_loss'):
            if metric == 'brier':
                a, b = (p-y)**2, (q-y)**2
            else:
                pp, qq = np.clip(p,.001,.999), np.clip(q,.001,.999)
                a = -(y*np.log(pp)+(1-y)*np.log1p(-pp))
                b = -(y*np.log(qq)+(1-y)*np.log1p(-qq))
            diff = b-a
            d = float(diff.mean())
            boot = (weights @ np.bincount(code, weights=diff, minlength=ng)) / denom
            pv = min(1., 2*(1+np.count_nonzero(np.abs(boot-d) >= abs(d)))/(draws+1))
            scores.append({'threshold':threshold, 'metric':metric, 'baseline':float(a.mean()), 'candidate':float(b.mean()), 'difference':d, 'ci_95':np.quantile(boot,[.025,.975]).tolist(), 'raw_p':pv})
    order = sorted(range(len(scores)), key=lambda i:scores[i]['raw_p'])
    last = 0.
    for rank, i in enumerate(order):
        last = max(last, min(1., (len(order)-rank)*scores[i]['raw_p']))
        scores[i]['holm_p'] = last
        del scores[i]['raw_p']
    return {'n':len(z), 'games':ng, 'players':int(z.player.nunique()), 'by_season':{str(k):int(v) for k,v in z.season.value_counts().sort_index().items()}, 'summaries':summaries, 'scores':scores, 'draws':draws, 'seed':seed}


def main():
    custody()
    before = hashes()
    with gzip.open(SOURCES[0], 'rt') as f:
        frame = prior.validate(json.load(f))
    excluded = set()
    for path in SOURCES[1:]:
        excluded.update(pd.read_csv(path, usecols=['game_id']).game_id.astype(int))
    result = calculate(prepare(frame, excluded))
    if before != hashes():
        raise RuntimeError('Source changed during study')
    result.update({'prereg_commit':COMMIT, 'source_sha256':before, 'excluded_rink_games':len(excluded), 'quarantined_players':sorted(prior.QUARANTINE)})
    (HERE / 'results.json').write_text(json.dumps(result, indent=2, allow_nan=False)+'\n')
    record = {'round':27829, 'status':'SCORED', 'family_id':FAMILY, 'sample_id':SAMPLE, 'family_look_index':1, 'overlapping_player_game_sample_look_index':3, 'overlapping_player_game_sample_status':'CLOSED', 'prior_overlapping_looks':['NHL_R27827_SCORER_GOALS_SCORED.jsonl', 'NHL_R27828_ASSISTS_SCORED.jsonl'], 'prereg_commit':COMMIT, 'n':result['n'], 'games':result['games'], 'comparisons':4, 'holm_p':[s['holm_p'] for s in result['scores']], 'results':'research/codex_buckwild_2026-11-17/round_27829/results.json', 'exposure':'source-exposed retrospective historical appearances; no market or promotion'}
    SCORED.write_text(json.dumps(record, sort_keys=True)+'\n')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
