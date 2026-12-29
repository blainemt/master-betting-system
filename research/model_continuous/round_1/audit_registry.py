"""Read-only snapshot of the existing shared-registry authority; no issuance."""
import datetime
import hashlib
import json
from pathlib import Path
from research.calibration_registry import registry

root = Path(__file__).resolve().parents[3]
home = root / 'research/calibration_registry'
board_path = root / 'research/calibration_board.json'
pointer = json.loads((home / 'current.json').read_text())
activation = json.loads((home / 'activation.json').read_text())
snapshot = registry.current()  # verifies pointer and all bundled hashes
board = json.loads(board_path.read_text())
now = datetime.datetime.now(datetime.timezone.utc)
probe = registry.annotate({'p': .9}, 'best20', asof=now)
result = {
    'observed_at_utc': now.isoformat(),
    'pointer': pointer,
    'activation_enabled': activation['enabled'],
    'snapshot_published_at': snapshot['published_at'],
    'evaluation_start': snapshot['evaluation_start'],
    'valid_until': snapshot['valid_until'],
    'operational_certificates': len(snapshot['operational_certificates']),
    'diagnostic_rows': snapshot['chronology_verified_diagnostic_rows'],
    'diagnostic_cells': snapshot['diagnostic_cells'],
    'board_sha256': hashlib.sha256(board_path.read_bytes()).hexdigest(),
    'board_marker': board.get('marker'),
    'board_generated_at': board.get('generated_at'),
    'board_certified_segments': len(board['certified_segments']),
    'board_operational_promotions': len(board['operational_promotions']),
    'fixture_eligible': probe['real_ticket_eligible'],
    'fixture_reasons': probe['registry_reasons'],
    'fixture_note': 'Synthetic gate probe, not a real Kalshi quote or an OOS trial.',
}
print(json.dumps(result, indent=2, sort_keys=True))
