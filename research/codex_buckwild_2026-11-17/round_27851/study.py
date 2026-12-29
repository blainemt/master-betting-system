"""Single registered historical soccer draw comparison; no live inputs."""
from collections import Counter, defaultdict, deque
from datetime import date, datetime, timedelta
from pathlib import Path
import gzip
import hashlib
import json
import subprocess
import numpy as np
from scipy.stats import nbinom, poisson

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
LEDGER = ROOT / 'research/codex_manager/look_ledger'
FAMILY = 'soccer_epl|match_draw|independent_nb015_vs_poisson'
SCORED = LEDGER / 'EPL_R27851_DRAW_SCORED.jsonl'
ABORT = LEDGER / 'EPL_R27851_DRAW_ABORT.jsonl'
REGISTER_COMMIT = '8b2b8bd6b'


def validate(rows):
    if len({r['id'] for r in rows}) != len(rows):
        raise ValueError('duplicate game ID')
    for year in (2020, 2021, 2022):
        season = [r for r in rows if r['season'] == year]
        home, away = Counter(r['home'] for r in season), Counter(r['away'] for r in season)
        if len(season) != 380 or len(home) != 20 or home.keys() != away.keys():
            raise ValueError(f'incomplete season {year}')
        if any(home[t] != 19 or away[t] != 19 for t in home):
            raise ValueError(f'unbalanced schedule {year}')
        if len({(r['home'], r['away']) for r in season}) != 380:
            raise ValueError(f'duplicate pairing {year}')


def parse(e):
    s = e.get('season', {})
    year = s.get('year')
    if year not in (2020, 2021, 2022):
        return None
    if s.get('slug') != f'{year}-{str(year + 1)[-2:]}-english-premier-league':
        raise ValueError('unexpected season slug')
    competitions = e.get('competitions', [])
    if len(competitions) != 1:
        raise ValueError('competition count')
    comp = competitions[0]
    if not comp.get('status', {}).get('type', {}).get('completed'):
        raise ValueError('not final')
    teams = comp.get('competitors', [])
    if len(teams) != 2 or {t.get('homeAway') for t in teams} != {'home', 'away'}:
        raise ValueError('invalid competitors')
    teams = {t['homeAway']: t for t in teams}
    ids = [str(e.get('id') or ''), str(teams['home'].get('id') or ''), str(teams['away'].get('id') or '')]
    if not all(ids) or ids[1] == ids[2]:
        raise ValueError('invalid identity')
    def goals(side):
        x = teams[side].get('score')
        if not isinstance(x, (str, int)) or not str(x).isdigit():
            raise ValueError('invalid score')
        return int(x)
    time = datetime.fromisoformat(e['date'].replace('Z', '+00:00'))
    if time.utcoffset() != timedelta(0):
        raise ValueError('non-UTC time')
    return dict(id=ids[0], season=year, day=time.date(), home=ids[1], away=ids[2], hg=goals('home'), ag=goals('away'))


def distribution(mu, kind):
    if mu < 0 or not np.isfinite(mu):
        raise ValueError('invalid mean')
    if mu == 0:
        a = np.zeros(51); a[0] = 1.; return a
    k = np.arange(51)
    if kind == 'poisson':
        return poisson.pmf(k, mu)
    if kind == 'nb':
        size = 1 / .15
        return nbinom.pmf(k, size, size / (size + mu))
    raise ValueError('invalid distribution')


def probabilities(h, a):
    return tuple(float(distribution(h, kind) @ distribution(a, kind)) for kind in ('poisson', 'nb'))


def predict(rows):
    by_day = defaultdict(list)
    for r in rows:
        by_day[r['day']].append(r)
    days = sorted(by_day)
    history = defaultdict(lambda: deque(maxlen=10))
    out = []
    ix = 0
    for day in days:
        while ix < len(days) and days[ix] <= day - timedelta(days=2):
            for r in by_day[days[ix]]:
                history[r['home']].append(r['hg']); history[r['away']].append(r['ag'])
            ix += 1
        for r in by_day[day]:
            h, a = history[r['home']], history[r['away']]
            if r['season'] in (2021, 2022) and len(h) >= 5 and len(a) >= 5:
                p, q = probabilities(np.mean(h), np.mean(a))
                out.append((r['id'], r['season'], p, q, int(r['hg'] == r['ag'])))
    return out


def score(rows, draws=5000):
    n = len(rows)
    if n < 100:
        raise ValueError('insufficient scoring matches')
    p = np.array([r[2] for r in rows]); q = np.array([r[3] for r in rows]); y = np.array([r[4] for r in rows])
    if len(set(y)) != 2 or not (np.isfinite(p).all() and np.isfinite(q).all()):
        raise ValueError('invalid outcomes or forecasts')
    cp, cq = np.clip(p, .001, .999), np.clip(q, .001, .999)
    pairs = [((p-y)**2, (q-y)**2), (-(y*np.log(cp)+(1-y)*np.log1p(-cp)), -(y*np.log(cq)+(1-y)*np.log1p(-cq)))]
    indices = np.random.default_rng(27851).integers(0, n, size=(draws, n))
    results, ps = {}, []
    for metric, (base, candidate) in zip(('brier', 'log_loss'), pairs):
        d = candidate-base; delta = float(d.mean()); boot = d[indices].mean(axis=1)
        pv = (1 + np.count_nonzero(np.abs(boot-delta) >= abs(delta))) / (draws+1)
        ps.append(pv)
        results[metric] = dict(baseline=float(base.mean()), candidate=float(candidate.mean()), difference=delta, ci95=np.quantile(boot, [.025, .975]).tolist())
    running = 0.
    for rank, i in enumerate(np.argsort(ps)):
        running = max(running, min(1., (2-rank)*ps[i])); results[('brier','log_loss')[i]]['holm_p'] = float(running)
    band = (q >= .7) & (q <= .9)
    return dict(n=n, season_counts=dict(Counter(str(r[1]) for r in rows)), baseline_mean=float(p.mean()), candidate_mean=float(q.mean()), draw_rate=float(y.mean()), band_70_90=dict(n=int(band.sum()), mean=float(q[band].mean()) if band.any() else None, hit_rate=float(y[band].mean()) if band.any() else None), metrics=results)


def verify():
    if SCORED.exists() or ABORT.exists() or (HERE/'results.json').exists():
        raise RuntimeError('look already disposed')
    for path in [HERE/'PREREG.md', HERE/'inputs.sha256', LEDGER/'EPL_R27851_DRAW_LOOK.jsonl']:
        saved = subprocess.check_output(['git','show',f'{REGISTER_COMMIT}:{path.relative_to(ROOT)}'], cwd=ROOT)
        if saved != path.read_bytes():
            raise ValueError('preregistration or source manifest changed')
    for path in LEDGER.glob('*SCORED*.jsonl'):
        for line in path.read_text().splitlines():
            if line.strip() and FAMILY in line:
                raise ValueError('existing scored family look; stop for audit')
    for line in (HERE/'inputs.sha256').read_text().splitlines():
        expected, name = line.split(maxsplit=1)
        if hashlib.sha256((ROOT/name).read_bytes()).hexdigest() != expected:
            raise ValueError('source hash mismatch')


def main():
    verify()
    try:
        rows = []
        for line in (HERE/'inputs.sha256').read_text().splitlines():
            _, name = line.split(maxsplit=1)
            archive = json.loads(gzip.decompress((ROOT/name).read_bytes()))
            events = archive.get('events')
            if not isinstance(events, list) or len(events) >= 1000:
                raise ValueError('archive absent or capped')
            for event in events:
                r = parse(event)
                if r is not None: rows.append(r)
        validate(rows)
        predictions = predict(rows)
        result = score(predictions)
        verify()
        result.update(status='scored_exploratory', initial_games=380, total_evaluation_games=760, bootstrap_draws=5000, seed=27851)
        with (HERE/'results.json').open('x') as f: json.dump(result, f, indent=2); f.write('\n')
        with SCORED.open('x') as f: f.write(json.dumps(dict(family_id=FAMILY, sample_id='EPL-DRAW-2021-2023-ESPN', look_index=1, status='SCORED_EXPLORATORY', results_path=str((HERE/'results.json').relative_to(ROOT))))+'\n')
        print(json.dumps(result, indent=2))
    except Exception as e:
        with ABORT.open('x') as f: f.write(json.dumps(dict(family_id=FAMILY, status='ABORTED', reason=str(e)))+'\n')
        raise


if __name__ == '__main__':
    main()
