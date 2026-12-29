"""Offline, immutable nightly shadow archive and later settlement evidence.

No market clients, RFQs, execution callbacks, or activation switches.
"""
import argparse
import datetime as dt
import hashlib
import json
import math
from pathlib import Path

from research.live_snipe.shadow import build_board

DEFAULT_ROOT = Path(__file__).with_name('shadow_nights')


def _write_once(path, payload):
    encoded = json.dumps(payload, sort_keys=True, indent=2, allow_nan=False) + '\n'
    path.parent.mkdir(parents=True, exist_ok=True)
    # Identical retries are harmless; different evidence never overwrites history.
    try:
        with path.open('x') as stream:
            stream.write(encoded)
    except FileExistsError:
        if path.read_text() != encoded:
            raise ValueError(f'Conflicting immutable evidence: {path}')
    return path


def append_night(root, night, rows, observed_at, source):
    """Night is an explicit local calendar date; observed_at is original scan time."""
    if dt.date.fromisoformat(night).isoformat() != night:
        raise ValueError('night must be YYYY-MM-DD')
    if isinstance(observed_at, bool) or not isinstance(observed_at, (int, float)) or not math.isfinite(observed_at):
        raise ValueError('observed_at must be finite Unix seconds')
    board = build_board(rows, now=observed_at)
    board.update(night=night, source=source)
    for row in board['observations']:
        row.update(accepted=False, order_ready=False)
    digest = hashlib.sha256(json.dumps(board, sort_keys=True, allow_nan=False).encode()).hexdigest()
    for index, row in enumerate(board['observations']):
        row['observation_id'] = f'{digest}:{index}'
    board['snapshot_id'] = digest
    return _write_once(Path(root) / night / f'{digest}.json', board)


def append_grade(root, observation_id, outcome, source, graded_at):
    """Outcome is for the exact observed side, verified against final settlement."""
    if outcome not in ('win', 'loss', 'void') or not source.strip():
        raise ValueError('Require win/loss/void and a settlement source')
    if isinstance(graded_at, bool) or not isinstance(graded_at, (int, float)) or not math.isfinite(graded_at):
        raise ValueError('graded_at must be finite Unix seconds')
    observations = {row['observation_id']: night for night, row in _observations(root)}
    if observation_id not in observations:
        raise ValueError('Unknown observation_id')
    payload = dict(observation_id=observation_id, outcome=outcome, source=source,
                   graded_at=graded_at, accepted=False, order_ready=False)
    key = hashlib.sha256(observation_id.encode()).hexdigest()
    return _write_once(Path(root) / observations[observation_id] / 'grades' / f'{key}.json', payload)


def _observations(root):
    for path in sorted(Path(root).glob('????-??-??/*.json')):
        board = json.loads(path.read_text())
        for row in board['observations']:
            yield board['night'], row


def grade_finals(root, finals):
    """Grade exact-ticker authoritative YES settlements, offline; skip nonfinals."""
    results = {}
    for final in finals:
        if final.get('status') != 'final':
            continue
        ticker = final.get('ticker')
        if not isinstance(ticker, str) or not ticker:
            raise ValueError('Final requires exact ticker')
        if final.get('yes_outcome') not in ('win', 'loss', 'void'):
            raise ValueError('Final requires yes_outcome win/loss/void')
        if ticker in results and results[ticker] != final:
            raise ValueError('Conflicting finals for ticker')
        results[ticker] = final
    paths = []
    for _, row in _observations(root):
        final = results.get(row.get('ticker'))
        if final is None or row.get('side') not in ('yes', 'no'):
            continue
        outcome = final['yes_outcome']
        if row['side'] == 'no' and outcome != 'void':
            outcome = 'loss' if outcome == 'win' else 'win'
        paths.append(append_grade(root, row['observation_id'], outcome,
                                  final['source'], final['graded_at']))
    return paths


def report(root, policy=None):
    if policy is not None:
        for key in ('min_nights', 'min_settled_markets'):
            if type(policy.get(key)) is not int or policy[key] < 1:
                raise ValueError(f'{key} must be a positive integer')
        cap = policy.get('max_brier')
        if type(cap) not in (int, float) or not math.isfinite(cap) or not 0 <= cap <= 1:
            raise ValueError('max_brier must be between zero and one')
        if not isinstance(policy.get('review_source'), str) or not policy['review_source'].strip():
            raise ValueError('Policy requires traceable review_source')
    observations = list(_observations(root))
    grades = {g['observation_id']: g for path in Path(root).glob('*/grades/*.json')
              for g in [json.loads(path.read_text())]}
    nights = sorted({path.parent.name for path in Path(root).glob('????-??-??/*.json')})
    groups = {}
    for label, admitted in [('admitted', True), ('rejected', False)]:
        rows = [r for _, r in observations if r['shadow_placeable'] is admitted]
        settled = [(r, grades[r['observation_id']]) for r in rows if r['observation_id'] in grades]
        scored = [(r['p_model'], int(g['outcome'] == 'win')) for r, g in settled
                  if g['outcome'] != 'void' and r.get('live_estimated') is True
                  and type(r.get('p_model')) in (int, float)
                  and math.isfinite(r['p_model']) and 0 <= r['p_model'] <= 1]
        groups[label] = dict(observations=len(rows), graded=len(settled), pending=len(rows)-len(settled),
                             scored=len(scored), brier=sum((p-y)**2 for p, y in scored)/len(scored) if scored else None)
    # Freeze the first admitted observation per ticker; repeated scans cannot
    # inflate market counts or cherry-pick the best probability after settlement.
    units = {}
    for night, row in sorted(observations, key=lambda item: (item[1].get('scan_ts') or 0, item[1]['observation_id'])):
        if row['shadow_placeable'] and row.get('ticker'):
            units.setdefault(row['ticker'], (night, row))
    scored = []
    for night, row in units.values():
        grade = grades.get(row['observation_id'])
        p = row.get('p_model')
        if (grade and grade['outcome'] != 'void' and row.get('live_estimated') is True
                and type(p) in (int, float) and math.isfinite(p) and 0 <= p <= 1):
            scored.append((night, (p - int(grade['outcome'] == 'win')) ** 2))
    evidence_nights = sorted({night for night, _ in scored})
    score = sum(value for _, value in scored) / len(scored) if scored else None
    reasons = []
    if policy is None:
        reasons.append('Evidence policy requires documented calibration review')
    else:
        if len(evidence_nights) < policy['min_nights']:
            reasons.append('Insufficient qualifying evidence nights')
        if len(scored) < policy['min_settled_markets']:
            reasons.append('Insufficient unique settled admitted markets')
        if score is None or score > policy['max_brier']:
            reasons.append('Calibration Brier threshold not met')
    return dict(status='NOT-READY' if reasons else 'READY', reasons=reasons,
                readiness_scope='analytical shadow evidence only', policy=policy,
                qualifying_nights=evidence_nights, settled_markets=len(scored),
                deduplicated_brier=score,
                nights_remaining=max(0, policy['min_nights'] - len(evidence_nights)) if policy else None,
                markets_remaining=max(0, policy['min_settled_markets'] - len(scored)) if policy else None,
                authorization='Blaine exact-leg yes on legs/price/amount still required',
                nights=nights, night_count=len(nights), observation_count=len(observations),
                unique_markets=len({r.get('ticker') for _, r in observations if r.get('ticker')}),
                groups=groups, accepted=False, order_ready=False)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=DEFAULT_ROOT)
    sub = parser.add_subparsers(dest='command', required=True)
    add = sub.add_parser('append')
    add.add_argument('--night', required=True)
    add.add_argument('--input', type=Path, required=True)
    add.add_argument('--observed-at', type=float, required=True)
    add.add_argument('--source', required=True)
    grade = sub.add_parser('grade')
    grade.add_argument('--observation-id', required=True)
    grade.add_argument('--outcome', choices=['win', 'loss', 'void'], required=True)
    grade.add_argument('--source', required=True)
    grade.add_argument('--graded-at', type=float, required=True)
    finals = sub.add_parser('grade-finals')
    finals.add_argument('--input', type=Path, required=True)
    summary = sub.add_parser('report')
    summary.add_argument('--policy', type=Path)
    args = parser.parse_args(argv)
    if args.command == 'append':
        payload = json.loads(args.input.read_text())
        rows = payload.get('observations', payload.get('cands', [])) if isinstance(payload, dict) else payload
        print(append_night(args.root, args.night, rows, args.observed_at, args.source))
    elif args.command == 'grade':
        print(append_grade(args.root, args.observation_id, args.outcome, args.source, args.graded_at))
    elif args.command == 'grade-finals':
        print(json.dumps([str(path) for path in grade_finals(args.root, json.loads(args.input.read_text()))]))
    else:
        policy = json.loads(args.policy.read_text()) if args.policy else None
        print(json.dumps(report(args.root, policy), indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
