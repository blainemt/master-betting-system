"""One-shot preregistered, exploratory soccer joint-score comparison."""
from collections import Counter, defaultdict, deque
from datetime import timedelta
from pathlib import Path
import gzip
import hashlib
import importlib.util
import json
import subprocess
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
LEDGER = ROOT / 'research/codex_manager/look_ledger'
PARSER = HERE.parent / 'round_27851/study.py'
PARSER_HASH = '59948138b1d59b0397200985ce5d5765faea5130779af4e247f5fae39ed7dcc9'
FAMILY = 'soccer_epl|opposing_team_score_joint|dependence_correction'
SCORED = LEDGER / 'EPL_R27852_JOINT_SCORED.jsonl'
ABORT = LEDGER / 'EPL_R27852_JOINT_ABORT.jsonl'
COMMIT = 'ecc99f319'


def probabilities(home, away):
    p = (1 + sum(x >= 2 for x in home)) / (2 + len(home))
    q = (1 + sum(x >= 2 for x in away)) / (2 + len(away))
    return p*q, p*q*(1 + .5*(1-p)*(1-q))


def predict(rows):
    by_day = defaultdict(list)
    for row in rows:
        by_day[row['day']].append(row)
    days = sorted(by_day)
    history = defaultdict(lambda: deque(maxlen=10))
    out, ix = [], 0
    for day in days:
        while ix < len(days) and days[ix] <= day - timedelta(days=2):
            for row in by_day[days[ix]]:
                history[row['home']].append(row['hg'])
                history[row['away']].append(row['ag'])
            ix += 1
        for row in by_day[day]:
            h, a = history[row['home']], history[row['away']]
            if row['season'] in (2021, 2022) and len(h) >= 5 and len(a) >= 5:
                p, q = probabilities(h, a)
                out.append((row['id'], row['season'], p, q, int(row['hg'] >= 2 and row['ag'] >= 2)))
    return out


def score(rows, draws=5000):
    n = len(rows)
    if n < 100 or len({r[0] for r in rows}) != n:
        raise ValueError('insufficient or duplicate games')
    p = np.array([r[2] for r in rows]); q = np.array([r[3] for r in rows]); y = np.array([r[4] for r in rows])
    if len(set(y)) != 2 or not np.isfinite(p).all() or not np.isfinite(q).all() or (p < 0).any() or (q > 1).any():
        raise ValueError('invalid outcome or probability')
    cp, cq = np.clip(p, .001, .999), np.clip(q, .001, .999)
    pairs = [((p-y)**2, (q-y)**2), (-(y*np.log(cp)+(1-y)*np.log1p(-cp)), -(y*np.log(cq)+(1-y)*np.log1p(-cq)))]
    indices = np.random.default_rng(27852).integers(0, n, size=(draws,n))
    results, ps = {}, []
    for name, (base, candidate) in zip(('brier','log_loss'), pairs):
        d = candidate-base; delta = float(d.mean()); boot = d[indices].mean(axis=1)
        ps.append((1+np.count_nonzero(np.abs(boot-delta) >= abs(delta)))/(draws+1))
        results[name] = dict(baseline=float(base.mean()), candidate=float(candidate.mean()), difference=delta, ci95=np.quantile(boot,[.025,.975]).tolist())
    running = 0.
    for rank, index in enumerate(np.argsort(ps)):
        running = max(running, min(1., (2-rank)*ps[index]))
        results[('brier','log_loss')[index]]['holm_p'] = float(running)
    band = (q >= .7) & (q <= .9)
    return dict(n=n, season_counts=dict(Counter(str(r[1]) for r in rows)), baseline_mean=float(p.mean()), candidate_mean=float(q.mean()), event_rate=float(y.mean()), band_70_90=dict(n=int(band.sum()), mean=float(q[band].mean()) if band.any() else None, hit_rate=float(y[band].mean()) if band.any() else None), metrics=results)


def verify():
    if SCORED.exists() or ABORT.exists() or (HERE/'results.json').exists():
        raise RuntimeError('look already disposed')
    for path in (HERE/'PREREG.md', HERE/'inputs.sha256', LEDGER/'EPL_R27852_JOINT_LOOK.jsonl'):
        if subprocess.check_output(['git','show',f'{COMMIT}:{path.relative_to(ROOT)}'], cwd=ROOT) != path.read_bytes():
            raise ValueError('registration changed')
    if hashlib.sha256(PARSER.read_bytes()).hexdigest() != PARSER_HASH:
        raise ValueError('parser changed')
    for line in (HERE/'inputs.sha256').read_text().splitlines():
        expected, name = line.split(maxsplit=1)
        if hashlib.sha256((ROOT/name).read_bytes()).hexdigest() != expected:
            raise ValueError('archive changed')


def main():
    verify()
    try:
        spec = importlib.util.spec_from_file_location('parser27851', PARSER)
        parser = importlib.util.module_from_spec(spec); spec.loader.exec_module(parser)
        rows = []
        for line in (HERE/'inputs.sha256').read_text().splitlines():
            _, name = line.split(maxsplit=1)
            archive = json.loads(gzip.decompress((ROOT/name).read_bytes()))
            events = archive.get('events')
            if not isinstance(events, list) or len(events) >= 1000:
                raise ValueError('archive missing or capped')
            for event in events:
                row = parser.parse(event)
                if row is not None: rows.append(row)
        parser.validate(rows)
        predictions = predict(rows)
        result = score(predictions)
        verify()
        result.update(status='scored_exploratory', bootstrap_draws=5000, seed=27852, evaluation_matches_available=760)
        with (HERE/'results.json').open('x') as f: json.dump(result, f, indent=2); f.write('\n')
        with SCORED.open('x') as f: f.write(json.dumps(dict(record_type='scored_look', status='SCORED_EXPLORATORY', round=27852, family_id=FAMILY, family_look_index=2, sample_id='EPL-MATCHES-2021-2023-ESPN', sample_look_index=2, max_scored_looks=3, prereg_commit=COMMIT, results_path=str((HERE/'results.json').relative_to(ROOT))))+'\n')
        print(json.dumps(result, indent=2))
    except Exception as e:
        with ABORT.open('x') as f: f.write(json.dumps(dict(record_type='aborted_look', family_id=FAMILY, status='ABORTED', reason=str(e)))+'\n')
        raise

if __name__ == '__main__': main()
