"""Advisory pre-read gate; not an evidence authenticator or service guard."""
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
import re

RELEASE = datetime.fromisoformat('2026-12-05T20:00:00+00:00')  # noon PST
DIGEST = re.compile(r'^[0-9a-f]{64}$')

class GateClosed(ValueError):
    pass

def parse_time(value):
    try:
        result = datetime.fromisoformat(value.replace('Z', '+00:00'))
        if result.tzinfo is None or result.utcoffset() is None:
            raise ValueError('naive')
        return result.astimezone(timezone.utc)
    except (AttributeError, TypeError, ValueError, OverflowError) as exc:
        raise GateClosed('invalid aware timestamp') from exc

def check_gate(now, study, frozen_hash, observed_hash, expected_ids, statuses, attestations):
    if parse_time(now) < RELEASE:
        raise GateClosed('embargo')
    if study not in {'136', '137', '138', '139'}:
        raise GateClosed('unknown study')
    if not all(isinstance(h, str) and DIGEST.fullmatch(h) for h in (frozen_hash, observed_hash)) or frozen_hash != observed_hash:
        raise GateClosed('selection digest missing or mismatch')
    if not isinstance(expected_ids, list) or not expected_ids or any(not isinstance(x, str) or not x for x in expected_ids) or len(expected_ids) != len(set(expected_ids)):
        raise GateClosed('invalid selection identity')
    if not isinstance(statuses, dict) or set(statuses) != set(expected_ids) or any(s != 'final' for s in statuses.values()):
        raise GateClosed('missing or nonfinal contract')
    required = ('source_hashes_verified', 'selection_replayed', 'pregame_times_verified', 'terms_verified', 'normal_final_or_void_evidence_verified', 'payout_source_verified')
    if not isinstance(attestations, dict) or any(attestations.get(k) is not True for k in required):
        raise GateClosed('missing evidence attestation')
    return True

def read_outcome_after_gate(path, *, now, study, frozen_hash, selection_bytes, expected_ids, statuses, attestations):
    """Read after assertions pass; input claims require independent verification.

    Do not construct assertions using outcomes before the original seal permits it.
    Inaccessible independent status means remain waiting.
    """
    observed = sha256(selection_bytes).hexdigest()
    check_gate(now, study, frozen_hash, observed, expected_ids, statuses, attestations)
    return Path(path).read_bytes()
