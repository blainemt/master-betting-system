"""Offline nightly intake of saved shadow boards; no collection or execution."""
import argparse
import hashlib
import json
from pathlib import Path

from research.live_snipe import calibration


def intake(root, night, input_path):
    """Use the board's original time, never the time at which it is imported."""
    input_path = Path(input_path)
    raw = input_path.read_bytes()
    board = json.loads(raw)
    if not isinstance(board, dict) or board.get('mode') != 'shadow':
        raise ValueError('Require a saved shadow board')
    rows = board.get('observations')
    if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
        raise ValueError('Require observations list of objects')
    # A digest identifies the exact input bytes independently of its filename.
    source = 'sha256:' + hashlib.sha256(raw).hexdigest()
    snapshot = calibration.append_night(root, night, rows, board.get('generated_at'), source)
    archived = json.loads(snapshot.read_text())
    counts = {}
    for row in archived['observations']:
        for reason in set(row['shadow_reasons']):
            counts[reason] = counts.get(reason, 0) + 1
    receipt = dict(
        schema_version=1, night=night, source=source,
        snapshot_id=archived['snapshot_id'], observed_at=archived['generated_at'],
        observations=len(rows), admitted=len(archived['candidates']),
        rejected=len(rows) - len(archived['candidates']), rejection_reasons=counts,
        accepted=False, order_ready=False,
        scope='historical shadow intake only; admission is not current readiness',
    )
    receipt_path = Path(root) / night / 'receipts' / (archived['snapshot_id'] + '.json')
    calibration._write_once(receipt_path, receipt)
    return receipt


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=calibration.DEFAULT_ROOT)
    parser.add_argument('--night', required=True)
    parser.add_argument('--input', type=Path, required=True)
    args = parser.parse_args(argv)
    receipt = intake(args.root, args.night, args.input)
    print(json.dumps(dict(receipt=receipt, calibration=calibration.report(args.root)), indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
