"""Synthetic-only release-boundary drill, not a production grader.

No files, network or real clocks. Caller-supplied time and attestations are not
authenticated; a real grader needs trusted time and independent source custody.
"""
from datetime import datetime
from zoneinfo import ZoneInfo

RELEASES = {
    'R141': datetime(2026, 12, 3, 12, tzinfo=ZoneInfo('America/Los_Angeles')),
    'R138B': datetime(2026, 12, 4, 12, tzinfo=ZoneInfo('America/Los_Angeles')),
}
CHECKS = frozenset({'identity', 'rules_and_voids', 'corrections', 'historical_depth'})


class Blocked(Exception):
    pass


def evaluate_fixture(study, now, expected_ids, attestations, settlement_loader):
    """Check time and evidence before calling a synthetic settlement loader."""
    if study not in RELEASES:
        raise Blocked('unknown study')
    if not isinstance(now, datetime) or now.tzinfo is None or now.utcoffset() is None:
        raise Blocked('timezone-aware time required')
    if now < RELEASES[study]:
        raise Blocked('outcome seal')
    if not isinstance(expected_ids, (tuple, list)) or not expected_ids:
        raise Blocked('nonempty manifest required')
    if any(not isinstance(x, str) or not x.startswith('SYNTH-') for x in expected_ids):
        raise Blocked('synthetic IDs only')
    if len(set(expected_ids)) != len(expected_ids):
        raise Blocked('duplicate expected ID')
    if not isinstance(attestations, dict) or set(attestations) != CHECKS:
        raise Blocked('attestation keys')
    if any(attestations[k] is not True for k in CHECKS):
        raise Blocked('unverified gate')
    rows = settlement_loader()
    if not isinstance(rows, (tuple, list)) or any(not isinstance(r, dict) for r in rows):
        raise Blocked('bad settlement records')
    ids = [r.get('id') for r in rows]
    if any(not isinstance(i, str) for i in ids) or len(ids) != len(set(ids)) or set(ids) != set(expected_ids):
        raise Blocked('settlement universe mismatch')
    for row in rows:
        if row.get('status') != 'settled' or row.get('result') not in ('yes', 'no', 'void', 'scalar'):
            raise Blocked('nonterminal or unknown result')
    return tuple(rows)
