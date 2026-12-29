"""Read-only shadow board. Public GET rescan, local JSON only; no RFQs or orders.

python -m research.live_snipe.shadow --input /tmp/scan3.json --espn ids.json \
    --output /tmp/shadow.json
Input is a list or {"cands": [...]}; ids maps game names to ESPN event IDs.
Without --espn, archive existing evidence offline without renewing timestamps.
"""
import argparse
import json
import math
import time
from pathlib import Path

from engine import parlay_rules
from research.live_snipe import freshness, select_combo

TIMESTAMP_FIELDS = ('scan_ts', 'quote_ts', 'model_ts')
REQUIRED_FIELDS = TIMESTAMP_FIELDS + ('state', 'est_stale')


def evidence_reasons(row, now):
    reasons = []
    for key in TIMESTAMP_FIELDS:
        ts = row.get(key)
        if (isinstance(ts, bool) or not isinstance(ts, (int, float))
                or not math.isfinite(ts) or not -5 <= now - ts <= freshness.MAX_AGE_S):
            label = {'scan_ts': 'live state stale', 'quote_ts': 'market quote stale'}.get(key, 'missing or stale freshness evidence')
            reasons.append(f'{key}: {label}')
    if row.get('state') != 'in':
        reasons.append('state: missing live state or non-live')
    if row.get('est_stale') is not False:
        reasons.append('est_stale: Model % not recomputed from fresh state')
    if row.get('market_status') not in ('active', 'open'):
        reasons.append('market_status: missing or not open')
    return reasons


def build_board(rows, now=None):
    """Retain rejected observations too, with explicit nulls; never invent source times."""
    now = time.time() if now is None else now
    observations = []
    for original in rows:
        row = dict(original)
        for key in REQUIRED_FIELDS:
            row.setdefault(key, None)
        reasons = evidence_reasons(row, now)
        try:
            leg = select_combo.to_leg(row)
            reasons.extend(parlay_rules.admit(leg)[1])
        except (KeyError, TypeError, ValueError, OverflowError) as exc:
            reasons.append(f'Cannot rebuild candidate: {exc}')
        row.update(shadow_placeable=not reasons, shadow_reasons=reasons)
        observations.append(row)
    return dict(schema_version=1, generated_at=now, mode='shadow', accepted=False,
                order_ready=False, authorization='Requires Blaine permission on exact legs/price/amount',
                candidates=[r for r in observations if r['shadow_placeable']], observations=observations)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, required=True)
    parser.add_argument('--espn', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args(argv)
    payload = json.loads(args.input.read_text())
    rows = payload['cands'] if isinstance(payload, dict) else payload
    if args.espn:
        rows = freshness.rescan_public(rows, json.loads(args.espn.read_text()))
    board = build_board(rows)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    temporary = args.output.with_name(args.output.name + '.tmp')
    temporary.write_text(json.dumps(board, indent=2, allow_nan=False) + '\n')
    temporary.replace(args.output)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
