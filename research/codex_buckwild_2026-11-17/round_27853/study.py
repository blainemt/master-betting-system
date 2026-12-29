"""Registered, one-shot paper-only historical draw-rate study."""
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
LOOK = LEDGER / 'EPL_R27853_DRAW_RECENCY_LOOK.jsonl'
SCORED = LEDGER / 'EPL_R27853_DRAW_RECENCY_SCORED.jsonl'
ABORT = LEDGER / 'EPL_R27853_DRAW_RECENCY_ABORT.jsonl'
HELPER = ROOT / 'research/codex_buckwild_2026-11-17/round_27851/study.py'
HELPER_HASH = '59948138b1d59b0397200985ce5d5765faea5130779af4e247f5fae39ed7dcc9'
REGISTER_COMMIT = '1be6793c8'
FAMILY = 'soccer_epl|match_draw|team_draw_frequency_recency'
SAMPLE = 'EPL-MATCHES-2021-2023-ESPN'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rates(history):
    a = np.asarray(history, dtype=float)
    if len(a) < 5 or len(a) > 10 or not np.isin(a, [0, 1]).all():
        raise ValueError('invalid team history')
    w = 2.0 ** (-np.arange(len(a))[::-1] / 4.0)
    return (1 + a.sum()) / (2 + len(a)), (1 + w @ a) / (2 + w.sum())


def predict(rows):
    by_day = defaultdict(list)
    for row in rows:
        by_day[row['day']].append(row)
    days = sorted(by_day)
    history = defaultdict(lambda: deque(maxlen=10))
    out = []
    i = 0
    for day in days:
        while i < len(days) and days[i] <= day - timedelta(days=2):
            for row in by_day[days[i]]:
                y = int(row['hg'] == row['ag'])
                history[row['home']].append(y)
                history[row['away']].append(y)
            i += 1
        for row in by_day[day]:
            h, a = history[row['home']], history[row['away']]
            if row['season'] in (2021, 2022) and len(h) >= 5 and len(a) >= 5:
                x, z = rates(h), rates(a)
                out.append((row['id'], row['season'], (x[0] + z[0])/2,
                            (x[1] + z[1])/2, int(row['hg'] == row['ag'])))
    return out


def score(rows, draws=5000):
    n = len(rows)
    if n < 100 or len({r[0] for r in rows}) != n:
        raise ValueError('insufficient or duplicate matches')
    p, q, y = (np.asarray([r[i] for r in rows], dtype=float) for i in (2, 3, 4))
    if set(y) != {0, 1} or not np.isfinite(p).all() or not np.isfinite(q).all() or not ((p > 0).all() and (p < 1).all() and (q > 0).all() and (q < 1).all()):
        raise ValueError('invalid predictions or outcomes')
    cp, cq = np.clip(p, .001, .999), np.clip(q, .001, .999)
    pairs = [('brier', (p-y)**2, (q-y)**2),
             ('log_loss', -(y*np.log(cp)+(1-y)*np.log1p(-cp)), -(y*np.log(cq)+(1-y)*np.log1p(-cq)))]
    indices = np.random.default_rng(27853).integers(0, n, size=(draws, n))
    result, pvalues = {}, []
    for name, base, candidate in pairs:
        diff = candidate - base
        delta = float(diff.mean())
        boot = diff[indices].mean(axis=1)
        pv = (1 + np.count_nonzero(np.abs(boot-delta) >= abs(delta))) / (draws+1)
        pvalues.append(pv)
        result[name] = dict(baseline=float(base.mean()), candidate=float(candidate.mean()), difference=delta, ci95=np.quantile(boot, [.025, .975]).tolist())
    running = 0.
    for rank, i in enumerate(np.argsort(pvalues)):
        running = max(running, min(1., (2-rank)*pvalues[i]))
        result[pairs[i][0]]['holm_p'] = float(running)
    band = (q >= .70) & (q <= .90)
    return dict(n=n, season_counts=dict(Counter(str(r[1]) for r in rows)), baseline_mean=float(p.mean()), candidate_mean=float(q.mean()), draw_rate=float(y.mean()), band_70_90=dict(n=int(band.sum()), mean=float(q[band].mean()) if band.any() else None, hit_rate=float(y[band].mean()) if band.any() else None), metrics=result)


def verify():
    if SCORED.exists() or ABORT.exists() or (HERE/'results.json').exists():
        raise RuntimeError('look already disposed')
    for path in [HERE/'PREREG.md', HERE/'inputs.sha256', LOOK]:
        committed = subprocess.check_output(['git', 'show', f'{REGISTER_COMMIT}:{path.relative_to(ROOT)}'], cwd=ROOT)
        if committed != path.read_bytes():
            raise ValueError('committed protocol or manifest changed')
    if sha(HELPER) != HELPER_HASH:
        raise ValueError('helper changed')
    expected_prior = {'EPL_R27851_DRAW_SCORED.jsonl', 'EPL_R27852_JOINT_SCORED.jsonl'}
    for name in expected_prior:
        if not (LEDGER/name).is_file():
            raise ValueError('missing prior cohort score')
    for path in LEDGER.glob('*SCORED*.jsonl'):
        for line in path.read_text().splitlines():
            if not line.strip():
                continue
            rec = json.loads(line)
            if rec.get('family_id') == FAMILY:
                raise ValueError('family already scored')
            if rec.get('sample_id') in (SAMPLE, 'EPL-DRAW-2021-2023-ESPN') and path.name not in expected_prior:
                raise ValueError('unexpected overlap or closed sample')
    for line in (HERE/'inputs.sha256').read_text().splitlines():
        expected, name = line.split(maxsplit=1)
        if sha(ROOT/name) != expected:
            raise ValueError('source hash mismatch')


def main():
    verify()
    try:
        spec = importlib.util.spec_from_file_location('prior_draw', HELPER)
        helper = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(helper)
        rows = []
        for line in (HERE/'inputs.sha256').read_text().splitlines():
            _, name = line.split(maxsplit=1)
            events = json.loads(gzip.decompress((ROOT/name).read_bytes())).get('events')
            if not isinstance(events, list) or len(events) >= 1000:
                raise ValueError('archive absent or capped')
            for event in events:
                row = helper.parse(event)
                if row is not None:
                    rows.append(row)
        helper.validate(rows)
        result = score(predict(rows))
        verify()
        result.update(status='scored_exploratory', initial_games=380, evaluation_games=760, bootstrap_draws=5000, seed=27853)
        with (HERE/'results.json').open('x') as f:
            json.dump(result, f, indent=2); f.write('\n')
        with SCORED.open('x') as f:
            f.write(json.dumps(dict(record_type='scored_look', status='SCORED_EXPLORATORY', round=27853, family_id=FAMILY, family_look_index=2, sample_id=SAMPLE, sample_look_index=3, sample_status='CLOSED', max_scored_looks=3, prereg_commit=REGISTER_COMMIT, results_path=str((HERE/'results.json').relative_to(ROOT))))+'\n')
        print(json.dumps(result, indent=2))
    except Exception as exc:
        with ABORT.open('x') as f:
            f.write(json.dumps(dict(record_type='aborted_look', status='ABORTED', round=27853, family_id=FAMILY, sample_id=SAMPLE, reason=str(exc)))+'\n')
        raise


if __name__ == '__main__':
    main()
