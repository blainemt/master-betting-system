"""Ledger of exposed comparisons. Run with --render to refresh LOOK_COUNTS.md.

Each row is one tested comparison, identified by sample, round and variant. A
look is a row; multiple metrics/signs in one round therefore count separately.
Register every attempted comparison, including ones with unavailable results.
Closure is a policy signal, not an audit-log write prohibition.

Approximate two-sided p values are reconstructed from 95% interval endpoints:
SE on each side is the corresponding distance from the estimate / z(.975).
For a null on either side use that side's SE. Holm step-down uses *all* rows
in the family, including missing results as p=1. Adjusted intervals invert the
full Holm procedure over the candidate null (other p values stay at zero null).
Asymmetric bootstrap percentiles need not follow this split-normal model; the
result is an approximation, not a reconstruction of the original bootstrap p
or a cure for invalid intervals, selective reporting, or unknown past looks.
"""
import argparse
import fcntl
import json
import math
import os
from pathlib import Path
from statistics import NormalDist

HERE = Path(__file__).resolve().parent
LEDGER = HERE / 'LOOK_LEDGER.jsonl'
OUTPUT = HERE / 'LOOK_COUNTS.md'
Z = NormalDist().inv_cdf(.975)


def _read():
    if not LEDGER.exists():
        return []
    with LEDGER.open() as f:
        fcntl.flock(f, fcntl.LOCK_SH)
        return [json.loads(line) for line in f if line.strip()]


def register_look(sample_id, round, variant, effect, ci, n):
    """Append idempotently; conflicting duplicate keys fail, even if closed."""
    if not isinstance(sample_id, str) or not sample_id.strip() or not isinstance(variant, str) or not variant.strip():
        raise ValueError('sample_id and variant must be nonempty strings')
    if not isinstance(round, (str, int)) or isinstance(round, bool) or str(round).strip() == '':
        raise ValueError('round must be a nonempty string or integer')
    if n is not None and (not isinstance(n, int) or isinstance(n, bool) or n < 0):
        raise ValueError('n must be a nonnegative integer or None')
    if (effect is None) != (ci is None):
        raise ValueError('effect and ci must both be present or both missing')
    if effect is not None:
        effect = float(effect)
        if not math.isfinite(effect) or not isinstance(ci, (tuple, list)) or len(ci) != 2:
            raise ValueError('finite effect and two CI endpoints required')
        ci = [float(x) for x in ci]
        if not all(math.isfinite(x) for x in ci) or not ci[0] < effect < ci[1]:
            raise ValueError('CI must strictly contain estimate')
    row = dict(sample_id=sample_id, round=str(round), variant=variant, effect=effect, ci=ci, n=n)
    LEDGER.parent.mkdir(parents=True, exist_ok=True)
    with LEDGER.open('a+') as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        f.seek(0)
        for line in f:
            prior = json.loads(line)
            if all(prior[k] == row[k] for k in ('sample_id', 'round', 'variant')):
                if any(prior[k] != row[k] for k in row):
                    raise ValueError('conflicting look already registered')
                return prior
        f.seek(0, os.SEEK_END)
        f.write(json.dumps(row, sort_keys=True, allow_nan=False) + '\n')
        f.flush()
        os.fsync(f.fileno())
    return row


def look_count(sample_id):
    return sum(r['sample_id'] == sample_id for r in _read())


def is_closed(sample_id):
    return look_count(sample_id) >= 3


def check_planned_looks(plans):
    """Check complete per-sample metric counts before opening outcomes.

    ``plans`` maps each stable, overlapping sample ID to its positive number
    of planned comparisons. This is a snapshot, not a reservation; concurrent
    registrations can consume capacity after the check. Callers must identify
    all overlapping families and coordinate/recheck before examining data.
    An overrun can still be registered for an honest audit trail.
    """
    if not isinstance(plans, dict) or not plans:
        raise ValueError('plans must be a nonempty mapping')
    for sample, planned in plans.items():
        if not isinstance(sample, str) or not sample.strip():
            raise ValueError('sample IDs must be nonempty strings')
        if not isinstance(planned, int) or isinstance(planned, bool) or planned <= 0:
            raise ValueError('planned counts must be positive integers')
    counts = {sample: 0 for sample in plans}
    for row in _read():
        if row['sample_id'] in counts:
            counts[row['sample_id']] += 1
    result = {sample: {'existing': counts[sample], 'planned': planned,
                       'remaining': max(0, 3 - counts[sample])}
              for sample, planned in plans.items()}
    exceeded = [sample for sample, info in result.items()
                if info['existing'] + info['planned'] > 3]
    if exceeded:
        raise ValueError('planned looks exceed capacity for: ' + ', '.join(sorted(exceeded)))
    return result


def _p(row, null=0.):
    if row['effect'] is None:
        return 1.0
    effect = row['effect']
    se = (effect-row['ci'][0] if null <= effect else row['ci'][1]-effect) / Z
    return math.erfc(abs(effect-null) / se / math.sqrt(2))


def _holm(ps):
    order = sorted(range(len(ps)), key=lambda i: ps[i])
    out = [0.] * len(ps)
    running = 0.
    for rank, i in enumerate(order):
        running = max(running, min(1., (len(ps)-rank) * ps[i]))
        out[i] = running
    return out


def holm_adjust(sample_id):
    """Return rows with approximate raw/adjusted p, inverted 95% CI, verdict."""
    rows = [r for r in _read() if r['sample_id'] == sample_id]
    ps = [_p(r) for r in rows]
    adjusted = _holm(ps)
    result = []
    for i, (row, p, q) in enumerate(zip(rows, ps, adjusted)):
        interval = None
        if row['effect'] is not None:
            e = row['effect']
            def boundary(direction):
                scale = (e-row['ci'][0] if direction < 0 else row['ci'][1]-e)
                inside, outside = e, e + direction * scale
                def q_at(x):
                    values = ps.copy()
                    values[i] = _p(row, x)
                    return _holm(values)[i]
                while q_at(outside) > .05:
                    outside = e + 2*(outside-e)
                for _ in range(60):
                    mid = (inside+outside)/2
                    if q_at(mid) > .05:
                        inside = mid
                    else:
                        outside = mid
                return (inside+outside)/2
            interval = [boundary(-1), boundary(1)]
        result.append({**row, 'p': p if interval else None, 'holm_p': q if interval else None,
                       'holm_ci': interval, 'verdict': ('unavailable' if interval is None else 'reject zero' if q <= .05 else 'not significant')})
    return result


def render():
    rows = _read()
    lines = ['# Exposed sample look counts', '', 'Generated by `python3 research/model_continuous/look_ledger.py --render`. Paper diagnostics only.', '', 'One look is one registered comparison/metric; multiple tests in one round count separately. Closed at 3 looks. Missing estimates count in Holm as p=1. Adjusted intervals are approximate split-normal Holm inversions; see look_ledger.py. Registration records exposure, including after closure; callers must check `is_closed` before new sensitivities.', '', '| Sample | Looks | Status | Holm verdict |', '|---|---:|---|---|']
    for sample in sorted({r['sample_id'] for r in rows}):
        rs = holm_adjust(sample)
        sig = sum(r['verdict'] == 'reject zero' for r in rs)
        missing = sum(r['verdict'] == 'unavailable' for r in rs)
        lines.append(f'| {sample} | {len(rs)} | {"closed" if len(rs)>=3 else "open"} | {sig} reject zero; {missing} unavailable |')
    lines += ['', 'Results are exploratory, include overlapping subsets, and are not held-out evidence. See the ledger for each estimate, interval and round.']
    OUTPUT.write_text('\n'.join(lines)+'\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--render', action='store_true', required=True)
    parser.parse_args()
    render()
